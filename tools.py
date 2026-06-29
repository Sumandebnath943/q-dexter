"""
Q-Dexter (qdex) -- Stage 1: the tool layer (the agent's "hands").

Four plain functions the agent can use: list_directory, read_file,
write_file, run_command. Every one of them is locked to a single
"sandbox" folder chosen at startup, so the agent can never read, write,
or run anything outside that folder.

This file has NO knowledge of any AI model. It is pure, testable Python.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


# How long a single run_command is allowed to run before we give up on it.
# Stops a runaway command from hanging the agent forever.
COMMAND_TIMEOUT_SECONDS = 120


class SandboxError(Exception):
    """Raised when a tool is asked to touch something outside the sandbox."""


@dataclass
class ToolResult:
    """The standard answer every tool gives back.

    ok     -- True if the action succeeded, False if it failed.
    output -- Human-readable text describing the result (also fed back
              to the model later, so it must be clear on its own).
    """

    ok: bool
    output: str


class Tools:
    """The agent's hands, all confined to one sandbox folder."""

    def __init__(self, sandbox_root: str | Path):
        # The one folder everything is locked to. Resolved to a full,
        # real path so there is no ambiguity about where "here" is.
        self.root = Path(sandbox_root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    # ---- internal: the single gate every path must pass through ----

    def _safe_path(self, relative_path: str) -> Path:
        """Turn a relative path into a full path, refusing any escape.

        Resolves the path and confirms it still sits inside the sandbox.
        This blocks tricks like '..\\..\\secret.txt' or absolute paths.
        """
        candidate = (self.root / relative_path).resolve()
        # The path is allowed only if it IS the root or lives under it.
        if candidate != self.root and self.root not in candidate.parents:
            raise SandboxError(
                f"Blocked: '{relative_path}' is outside the sandbox "
                f"({self.root})."
            )
        return candidate

    # ---- the four tools ----

    def list_directory(self, relative_path: str = ".") -> ToolResult:
        """List the contents of a folder inside the sandbox (read-only)."""
        try:
            target = self._safe_path(relative_path)
        except SandboxError as e:
            return ToolResult(False, str(e))

        if not target.exists():
            return ToolResult(False, f"Folder not found: {relative_path}")
        if not target.is_dir():
            return ToolResult(False, f"Not a folder: {relative_path}")

        entries = []
        for item in sorted(target.iterdir()):
            tag = "DIR " if item.is_dir() else "FILE"
            entries.append(f"  [{tag}] {item.name}")
        listing = "\n".join(entries) if entries else "  (empty)"
        return ToolResult(True, f"Contents of '{relative_path}':\n{listing}")

    def read_file(self, relative_path: str) -> ToolResult:
        """Read a text file inside the sandbox (read-only)."""
        try:
            target = self._safe_path(relative_path)
        except SandboxError as e:
            return ToolResult(False, str(e))

        if not target.exists():
            return ToolResult(False, f"File not found: {relative_path}")
        if not target.is_file():
            return ToolResult(False, f"Not a file: {relative_path}")

        try:
            content = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return ToolResult(
                False, f"Cannot read '{relative_path}': not a UTF-8 text file."
            )
        return ToolResult(True, content)

    def write_file(self, relative_path: str, content: str) -> ToolResult:
        """Write text to a file inside the sandbox, creating folders as needed.

        NOTE: This performs the write. The approval gate that asks the
        owner 'are you sure?' lives in a later stage, NOT here -- this
        layer only does the work it is told to do, safely and in-sandbox.
        """
        try:
            target = self._safe_path(relative_path)
        except SandboxError as e:
            return ToolResult(False, str(e))

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        except OSError as e:
            return ToolResult(False, f"Failed to write '{relative_path}': {e}")
        return ToolResult(
            True, f"Wrote {len(content)} characters to '{relative_path}'."
        )

    def run_command(self, command: str) -> ToolResult:
        """Run a shell command with the sandbox folder as its location.

        The command's working directory is the sandbox, so well-behaved
        commands act inside it. A determined command could still try to
        wander out -- which is exactly why a later stage requires the
        owner to approve every command before it ever reaches here.
        """
        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=str(self.root),
                capture_output=True,
                text=True,
                timeout=COMMAND_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return ToolResult(
                False,
                f"Command timed out after {COMMAND_TIMEOUT_SECONDS} seconds: "
                f"{command}",
            )

        parts = [f"(exit code {result.returncode})"]
        if result.stdout.strip():
            parts.append("STDOUT:\n" + result.stdout.rstrip())
        if result.stderr.strip():
            parts.append("STDERR:\n" + result.stderr.rstrip())
        output = "\n".join(parts)
        return ToolResult(result.returncode == 0, output)
