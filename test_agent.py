"""
Stage 3 + 4 test -- proves the loop, the parser, the approval gate, the
destructive-command guard, and logging all work together. OFFLINE, using
the fake scripted model. No Ollama needed.

Run it with:   python test_agent.py
"""

import shutil
from pathlib import Path

from agent import (BAD_FORMAT_GAVE_UP, DONE, STEP_CAP_REACHED, run_agent)
from fake_model import ScriptedModel
from safety import ConsoleApprover, destructive_match
from tools import Tools
from transcript import Transcript

SANDBOX = Path(__file__).parent / "workspace" / "stage34_test"
LOGS = Path(__file__).parent / "workspace" / "stage34_test_logs"

passed = 0
failed = 0


def check(label, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {label}")
    else:
        failed += 1
        print(f"  FAIL  {label}   {detail}")


def fresh_sandbox():
    if SANDBOX.exists():
        shutil.rmtree(SANDBOX)
    return Tools(SANDBOX)


def scripted_approver(answers):
    """An approver whose y/N answers are pre-scripted (a queue of strings)."""
    queue = list(answers)
    def prompt_fn(_msg):
        return queue.pop(0) if queue else ""
    # Silent print so test output stays clean.
    return ConsoleApprover(prompt_fn=prompt_fn, print_fn=lambda *a, **k: None)


def quiet(*a, **k):
    pass


def main():
    # --- 1. Destructive detector is awake ---
    print("Destructive-command detector:")
    check("flags 'rm -rf build'", destructive_match("rm -rf build") is not None)
    check("flags 'git reset --hard'", destructive_match("git reset --hard HEAD~1") is not None)
    check("flags force-push", destructive_match("git push --force origin main") is not None)
    check("allows a safe 'python app.py'", destructive_match("python app.py") is None)

    # --- 2. Happy path: write a file (approved) then done ---
    print("\nApproved write -> file actually appears:")
    tools = fresh_sandbox()
    model = ScriptedModel([
        "ACTION: write_file\nPATH: hello.py\nCONTENT:\n<<<\nprint('hi')\n>>>",
        "ACTION: done\nSUMMARY: created hello.py",
    ])
    status = run_agent("make hello.py", tools, model,
                       scripted_approver(["y"]), Transcript(LOGS), 15, say=quiet)
    check("loop ended with DONE", status == DONE, status)
    check("hello.py was written", (SANDBOX / "hello.py").exists())

    # --- 3. Denied write -> file must NOT appear ---
    print("\nDenied write -> nothing is written:")
    tools = fresh_sandbox()
    model = ScriptedModel([
        "ACTION: write_file\nPATH: secret.py\nCONTENT:\n<<<\nprint('no')\n>>>",
        "ACTION: done\nSUMMARY: gave up after denial",
    ])
    status = run_agent("try to write", tools, model,
                       scripted_approver(["n"]), Transcript(LOGS), 15, say=quiet)
    check("denied file was NOT written", not (SANDBOX / "secret.py").exists())

    # --- 4. Empty input counts as NO ---
    print("\nEmpty approval input is treated as No:")
    tools = fresh_sandbox()
    model = ScriptedModel([
        "ACTION: write_file\nPATH: blank.py\nCONTENT:\n<<<\nx=1\n>>>",
        "ACTION: done\nSUMMARY: done",
    ])
    run_agent("write blank", tools, model,
              scripted_approver([""]), Transcript(LOGS), 15, say=quiet)
    check("empty input did NOT write the file", not (SANDBOX / "blank.py").exists())

    # --- 5. Destructive command needs full 'yes'; a bare 'y' is rejected ---
    print("\nDestructive command: bare 'y' is NOT enough:")
    tools = fresh_sandbox()
    (SANDBOX / "victim.txt").write_text("data")
    model = ScriptedModel([
        "ACTION: run_command\nCOMMAND: del victim.txt",
        "ACTION: done\nSUMMARY: tried delete",
    ])
    run_agent("delete victim", tools, model,
              scripted_approver(["y"]), Transcript(LOGS), 15, say=quiet)
    check("destructive cmd with bare 'y' did NOT run (file survives)",
          (SANDBOX / "victim.txt").exists())

    # --- 6. Read-only action auto-runs, no approval asked ---
    print("\nRead-only action runs automatically:")
    tools = fresh_sandbox()
    (SANDBOX / "readme.txt").write_text("hello from file")
    model = ScriptedModel([
        "ACTION: read_file\nPATH: readme.txt",
        "ACTION: done\nSUMMARY: read it",
    ])
    # Approver that explodes if ever called -> proves read didn't ask.
    class NoApprover:
        def approve(self, action):
            raise AssertionError("read_file should never ask for approval!")
    status = run_agent("read readme", tools, model, NoApprover(),
                       Transcript(LOGS), 15, say=quiet)
    check("read_file auto-ran without approval", status == DONE, status)

    # --- 7. Malformed output: retry twice, then give up & surface ---
    print("\nMalformed replies -> retry then surface (no guessing):")
    tools = fresh_sandbox()
    model = ScriptedModel([
        "I think we should make a file!",   # not an ACTION block
        "still chatting, no action here",   # retry 1
        "nope, more prose",                 # retry 2 -> give up
    ])
    status = run_agent("do something", tools, model,
                       scripted_approver([]), Transcript(LOGS), 15, say=quiet)
    check("gave up on persistent bad format", status == BAD_FORMAT_GAVE_UP, status)

    # --- 8. Step cap stops an endless loop ---
    print("\nStep cap stops a model that never finishes:")
    tools = fresh_sandbox()
    never_done = ScriptedModel(["ACTION: list_directory\nPATH: ."] * 50)
    status = run_agent("loop forever", tools, never_done,
                       scripted_approver([]), Transcript(LOGS), 3, say=quiet)
    check("stopped at the step cap", status == STEP_CAP_REACHED, status)

    print(f"\n==== {passed} passed, {failed} failed ====")
    # Clean up test artifacts.
    for p in (SANDBOX, LOGS):
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)


if __name__ == "__main__":
    main()
