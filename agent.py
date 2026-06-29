"""
Q-Dexter (qdex) -- Stage 3: the agent loop, plus the command-line entry.

The loop:
  send GOAL -> model proposes ONE action -> we parse it ->
  read/list run automatically, write/run wait for your approval ->
  the result is fed back to the model -> repeat ->
  stop when the model says 'done', the step cap is hit, or the model
  keeps breaking the format.

Every moving part (model, approver, output) is injected, so the whole
loop can be tested offline with a fake model. The real wiring lives in
main() at the bottom.
"""

from __future__ import annotations

import argparse
import sys

import config
from model_backend import ModelError, OllamaModel
from parser import ParseError, parse_action
from prompt import SYSTEM_PROMPT
from safety import ConsoleApprover
from tools import Tools
from transcript import Transcript

# How many times in a row we let the model break the format before we
# give up and show the owner the raw text. (Brief: retry up to 2.)
MAX_FORMAT_RETRIES = 2

# Status strings the loop can end with (handy for tests + reporting).
DONE = "done"
STEP_CAP_REACHED = "step_cap_reached"
BAD_FORMAT_GAVE_UP = "bad_format_gave_up"


def _execute(tools: Tools, action):
    """Run a parsed action against the sandboxed tools; return ToolResult."""
    if action.kind == "list_directory":
        return tools.list_directory(action.path)
    if action.kind == "read_file":
        return tools.read_file(action.path)
    if action.kind == "write_file":
        return tools.write_file(action.path, action.content or "")
    if action.kind == "run_command":
        return tools.run_command(action.command)
    raise ValueError(f"Cannot execute action kind: {action.kind}")


def run_agent(goal, tools, model, approver, transcript, max_steps, say=print):
    """Drive one goal to completion (or to a safe stop). Returns a status."""
    say(f"\nGOAL: {goal}")
    say(f"Sandbox: {tools.root}")
    say(f"Model: {getattr(model, 'model', 'fake')}   Step cap: {max_steps}\n")
    transcript.log("GOAL", goal)
    transcript.log("SANDBOX", str(tools.root))

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"GOAL: {goal}"},
    ]

    steps = 0
    format_fails = 0

    while steps < max_steps:
        # --- ask the model for its next action ---
        try:
            reply = model.chat(messages)
        except ModelError as e:
            say(f"\n[stopped] {e}")
            transcript.log("MODEL ERROR", str(e))
            return "model_error"

        transcript.log("MODEL REPLY (raw)", reply)
        messages.append({"role": "assistant", "content": reply})

        # --- parse it (strictly) ---
        try:
            action = parse_action(reply)
            format_fails = 0
        except ParseError as e:
            format_fails += 1
            transcript.log("FORMAT ERROR", f"{e}\n--- raw reply ---\n{reply}")
            if format_fails > MAX_FORMAT_RETRIES:
                say("\n[stopped] The model kept breaking the required format.")
                say("Showing its last raw reply instead of acting on it:\n")
                say(reply)
                transcript.log("GAVE UP", "Too many format errors; surfaced raw reply.")
                return BAD_FORMAT_GAVE_UP
            # Ask it to reformat and try again (this does not use a step).
            correction = (
                f"Your reply did not match the required format: {e} "
                "Reply with EXACTLY ONE valid ACTION block and nothing else."
            )
            messages.append({"role": "user", "content": correction})
            say(f"  (model output was malformed; asking it to retry "
                f"{format_fails}/{MAX_FORMAT_RETRIES})")
            continue

        steps += 1

        # --- done? ---
        if action.kind == "done":
            say(f"\n[done] {action.summary}")
            transcript.log("DONE", action.summary or "")
            return DONE

        # --- read-only actions run automatically ---
        if action.kind in ("list_directory", "read_file"):
            say(f"[auto] {action.kind}: {action.path}")
            transcript.log("AUTO ACTION", f"{action.kind} {action.path}")
            result = _execute(tools, action)

        # --- write/run actions require explicit approval ---
        else:
            transcript.log(
                "ACTION PROPOSED",
                f"{action.kind}: {action.path or action.command}",
            )
            approved = approver.approve(action)
            transcript.log("APPROVAL", "APPROVED" if approved else "DENIED")
            if approved:
                say(f"[approved] running {action.kind}")
                result = _execute(tools, action)
            else:
                say("[denied] action was not approved")
                # Tell the model so it can choose another path.
                result = type("R", (), {"ok": False,
                              "output": "The human did NOT approve this action."})()

        # --- feed the result back to the model ---
        transcript.log("RESULT", result.output)
        say(f"  -> {'ok' if result.ok else 'failed'}")
        messages.append({"role": "user", "content": f"RESULT:\n{result.output}"})

    # --- ran out of steps ---
    say(f"\n[stopped] Reached the step cap of {max_steps} without finishing.")
    transcript.log("STEP CAP", f"Reached {max_steps} steps; stopping.")
    return STEP_CAP_REACHED


def main(argv=None):
    """Command-line entry point for the `qdex` agent."""
    parser = argparse.ArgumentParser(
        prog="qdex",
        description="Q-Dexter: a local, sandboxed CLI coding agent.",
    )
    parser.add_argument(
        "--dir", default="workspace",
        help="The sandbox folder the agent may read/write/run in "
             "(default: ./workspace).",
    )
    parser.add_argument(
        "--goal", default=None,
        help="The plain-English goal. If omitted, you'll be asked for it.",
    )
    parser.add_argument(
        "--max-steps", type=int, default=config.MAX_STEPS,
        help=f"Max actions before stopping (default: {config.MAX_STEPS}).",
    )
    args = parser.parse_args(argv)

    goal = args.goal or input("What should Q-Dexter do? ").strip()
    if not goal:
        print("No goal given. Nothing to do.")
        return

    tools = Tools(args.dir)
    model = OllamaModel()
    approver = ConsoleApprover()
    transcript = Transcript("logs")

    print("=" * 60)
    print(" Q-Dexter (qdex) -- write_file and run_command need your 'y'.")
    print(f" Transcript: {transcript.path}")
    print("=" * 60)

    status = run_agent(goal, tools, model, approver, transcript, args.max_steps)
    print(f"\nFinished with status: {status}")
    print(f"Full transcript saved to: {transcript.path}")


if __name__ == "__main__":
    sys.exit(main())
