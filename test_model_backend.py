"""
Stage 2 test -- proves the model backend behaves sanely even before
Ollama is installed. No model required.

Run it with:   python test_model_backend.py
"""

import config
from model_backend import ModelError, OllamaModel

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
    # 1. The backend reads its model name from config (the swap slot).
    print("Swap-slot wiring:")
    m = OllamaModel()
    check("backend uses config.AGENT_MODEL", m.model == config.AGENT_MODEL,
          f"got {m.model!r}")

    # 2. Point it at a port where nothing is listening and confirm we get
    #    a CLEAR, friendly error -- not a raw crash. (Simulates 'Ollama
    #    not installed/running yet'.)
    print("\nFriendly failure when Ollama is absent:")
    offline = OllamaModel(host="http://localhost:9")  # port 9 = nothing there
    try:
        offline.chat([{"role": "user", "content": "hello"}])
        check("raises a clear ModelError", False, "no error was raised")
    except ModelError as e:
        msg = str(e)
        check("raises a clear ModelError", True)
        check("error mentions Ollama plainly", "Ollama" in msg, msg)

    print(f"\n==== {passed} passed, {failed} failed ====")


if __name__ == "__main__":
    main()
