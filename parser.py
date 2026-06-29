"""
Q-Dexter (qdex) -- the parser (the agent's "ears").

Turns the model's raw reply into exactly one structured Action. It is
deliberately STRICT: if the reply does not match the agreed format, it
raises ParseError with a plain-English reason instead of guessing. The
loop uses that reason to ask the model to try again.

Being strict is intentional. A small model may break the format at
first -- we want to SEE that honestly, not paper over it.
"""

from __future__ import annotations

from dataclasses import dataclass

# The five action kinds the model is allowed to use.
VALID_KINDS = {"list_directory", "read_file", "write_file", "run_command", "done"}

# Delimiters that fence the file body in a write_file block.
CONTENT_OPEN = "<<<"
CONTENT_CLOSE = ">>>"


class ParseError(Exception):
    """The reply did not match the required format. Message = why."""


@dataclass
class Action:
    """One parsed instruction from the model."""

    kind: str
    path: str | None = None
    content: str | None = None
    command: str | None = None
    summary: str | None = None


def _first_field(lines: list[str], label: str) -> str:
    """Return the value after 'LABEL:' on the first matching line."""
    prefix = label + ":"
    for line in lines:
        if line.strip().startswith(prefix):
            return line.split(":", 1)[1].strip()
    raise ParseError(f"Missing '{label}:' line for this action.")


def parse_action(reply: str) -> Action:
    """Parse a model reply into one Action, or raise ParseError."""
    text = reply.strip()
    if not text:
        raise ParseError("Empty reply. Send exactly one ACTION block.")

    lines = text.splitlines()

    # The first non-blank line must be 'ACTION: <kind>'.
    first = next((ln for ln in lines if ln.strip()), "")
    if not first.strip().startswith("ACTION:"):
        raise ParseError(
            "Reply must start with 'ACTION:'. Send exactly one ACTION block "
            "and nothing else."
        )

    kind = first.split(":", 1)[1].strip()
    if kind not in VALID_KINDS:
        raise ParseError(
            f"Unknown action '{kind}'. Use one of: "
            f"{', '.join(sorted(VALID_KINDS))}."
        )

    if kind in ("list_directory", "read_file"):
        path = _first_field(lines, "PATH")
        if not path:
            raise ParseError("PATH is empty.")
        return Action(kind=kind, path=path)

    if kind == "run_command":
        command = _first_field(lines, "COMMAND")
        if not command:
            raise ParseError("COMMAND is empty.")
        return Action(kind=kind, command=command)

    if kind == "done":
        summary = _first_field(lines, "SUMMARY")
        return Action(kind=kind, summary=summary)

    # kind == "write_file": needs PATH then a CONTENT block fenced by <<< >>>
    path = _first_field(lines, "PATH")
    if not path:
        raise ParseError("PATH is empty.")

    if CONTENT_OPEN not in lines or CONTENT_CLOSE not in lines:
        raise ParseError(
            f"write_file needs the file body between a line '{CONTENT_OPEN}' "
            f"and a line '{CONTENT_CLOSE}'."
        )

    open_at = lines.index(CONTENT_OPEN)
    close_at = lines.index(CONTENT_CLOSE)
    if close_at <= open_at:
        raise ParseError(f"'{CONTENT_CLOSE}' must come after '{CONTENT_OPEN}'.")

    body = "\n".join(lines[open_at + 1:close_at])
    return Action(kind="write_file", path=path, content=body)
