"""
Q-Dexter (qdex) -- Stage 4: the safety gate.

Two jobs:
1. Decide if a command looks DESTRUCTIVE (delete/format/force-push/etc.)
   and therefore deserves an extra, harder confirmation.
2. Ask the human for approval before any write_file or run_command.

The default answer is ALWAYS No. Empty input is No. Only an explicit
'y' approves a normal action; a destructive command requires the full
word 'yes'. This mirrors the PentaCMD CLI tool's discipline.
"""

from __future__ import annotations

# Patterns that mark a command as destructive. Matching is case-insensitive
# and substring-based, so 'rm ' catches 'rm -rf' etc. Mirrors the spirit of
# PentaCMD's destructive-keyword list; extend here if the owner wants more.
DESTRUCTIVE_PATTERNS = [
    "rm ", "rm -", "rmdir", "rd ", "del ", "del/", "erase ",
    "format ", "mkfs", "dd ", "fdisk", "diskpart",
    "git reset --hard", "git clean", "push --force", "push -f", "--force",
    "remove-item", "ri ", "shutdown", "reboot",
    "reg delete", "takeown", "truncate", "> /dev/", ":/dev/",
]


def destructive_match(command: str) -> str | None:
    """Return the first destructive pattern found in the command, or None."""
    low = command.lower()
    for pattern in DESTRUCTIVE_PATTERNS:
        if pattern in low:
            return pattern.strip()
    return None


class ConsoleApprover:
    """Asks the human to approve write_file / run_command at the terminal.

    `prompt_fn` and `print_fn` are injectable so tests can drive the
    prompts without a real keyboard.
    """

    def __init__(self, prompt_fn=input, print_fn=print):
        self._ask = prompt_fn
        self._say = print_fn

    def approve(self, action) -> bool:
        """Show the action in full, then return True only on explicit yes."""
        if action.kind == "write_file":
            return self._approve_write(action)
        if action.kind == "run_command":
            return self._approve_command(action)
        # Read-only actions never reach here, but fail safe just in case.
        return False

    # ---- write_file ----

    def _approve_write(self, action) -> bool:
        self._say("\n" + "=" * 60)
        self._say(f"WRITE FILE -> {action.path}")
        self._say("-" * 60)
        self._say(action.content if action.content else "(empty file)")
        self._say("=" * 60)
        answer = self._ask("Approve writing this file? [y/N]: ").strip().lower()
        return answer == "y" or answer == "yes"

    # ---- run_command ----

    def _approve_command(self, action) -> bool:
        self._say("\n" + "=" * 60)
        self._say(f"RUN COMMAND:  {action.command}")
        self._say("=" * 60)

        hit = destructive_match(action.command or "")
        if hit is None:
            answer = self._ask("Approve running this command? [y/N]: ").strip().lower()
            return answer == "y" or answer == "yes"

        # Destructive: warn by name and demand the full word 'yes'.
        self._say(f"!! WARNING: this looks DESTRUCTIVE (matched: '{hit}').")
        self._say("!! This could delete or overwrite data irreversibly.")
        answer = self._ask(
            "Type the full word 'yes' to run it, anything else cancels: "
        ).strip().lower()
        return answer == "yes"
