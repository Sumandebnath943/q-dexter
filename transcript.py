"""
Q-Dexter (qdex) -- the transcript logger.

Writes a plain-text record of every run: the goal, each proposed action,
every approval decision, and every result. One timestamped file per run,
stored in a 'logs/' folder beside the program (NOT in the sandbox).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path


class Transcript:
    """A simple append-only log file for one agent run."""

    def __init__(self, logs_dir: str | Path):
        self.dir = Path(logs_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.path = self.dir / f"run_{stamp}.log"
        # Touch the file so it exists immediately.
        self.path.write_text("", encoding="utf-8")

    def log(self, section: str, body: str = "") -> None:
        """Append one labeled entry, with a timestamp."""
        when = datetime.now().strftime("%H:%M:%S")
        entry = f"[{when}] {section}\n"
        if body:
            # Indent the body so the log stays readable.
            indented = "\n".join("    " + line for line in body.splitlines())
            entry += indented + "\n"
        entry += "\n"
        with self.path.open("a", encoding="utf-8") as f:
            f.write(entry)
