"""
Stage 1 test -- run this to prove the four tools work AND that the
sandbox lock cannot be escaped. No AI model involved.

Run it with:   python test_tools.py

It prints PASS / FAIL for each check and a final tally. Every line is
plain English so you can see exactly what was tested.
"""

from pathlib import Path

from tools import Tools

# A throwaway sandbox just for this test, inside the project's workspace.
SANDBOX = Path(__file__).parent / "workspace" / "stage1_test"

passed = 0
failed = 0


def check(label: str, condition: bool, detail: str = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {label}")
    else:
        failed += 1
        print(f"  FAIL  {label}   {detail}")


def main() -> None:
    tools = Tools(SANDBOX)
    print(f"Sandbox folder: {tools.root}\n")

    # 1. write_file then read_file should round-trip the same text.
    print("Writing and reading a file:")
    w = tools.write_file("hello.txt", "Hello Q-Dexter")
    check("write_file reports success", w.ok, w.output)
    r = tools.read_file("hello.txt")
    check("read_file returns the same text", r.ok and r.output == "Hello Q-Dexter", r.output)

    # 2. list_directory should show the file we just made.
    print("\nListing the folder:")
    l = tools.list_directory(".")
    check("list_directory shows hello.txt", l.ok and "hello.txt" in l.output, l.output)

    # 3. run_command should execute and capture output.
    print("\nRunning a command:")
    c = tools.run_command("echo command-works")
    check("run_command succeeds", c.ok, c.output)
    check("run_command captures output", "command-works" in c.output, c.output)

    # 4. The important one: escaping the sandbox must be BLOCKED.
    print("\nTrying to escape the sandbox (these MUST be blocked):")
    esc1 = tools.read_file("../../escape.txt")
    check("blocks read above the sandbox", not esc1.ok and "Blocked" in esc1.output, esc1.output)
    esc2 = tools.write_file("../escape.txt", "nope")
    check("blocks write above the sandbox", not esc2.ok and "Blocked" in esc2.output, esc2.output)
    # An absolute path pointing elsewhere must also be refused.
    esc3 = tools.write_file("C:/Windows/Temp/qdex_escape.txt", "nope")
    check("blocks absolute path outside sandbox", not esc3.ok and "Blocked" in esc3.output, esc3.output)

    # 5. Reading something that isn't there fails cleanly (no crash).
    print("\nGraceful failure on missing file:")
    m = tools.read_file("does_not_exist.txt")
    check("missing file fails cleanly", not m.ok and "not found" in m.output.lower(), m.output)

    print(f"\n==== {passed} passed, {failed} failed ====")


if __name__ == "__main__":
    main()
