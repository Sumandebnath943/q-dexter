# Q-Dexter (`qdex`) — a local, sandboxed CLI coding agent

**Portfolio Project 3.** Q-Dexter is a command-line agent that takes a
plain-English, multi-step goal and *actually carries it out* — reading
files, writing files, and running commands — by wrapping a local language
model in a tool-use loop. Every write and every command requires explicit
human approval before it runs. Nothing touches anything outside one
sandbox folder.

Its "brain" is designed to be the fine-tuned **Qwen2.5-Coder-1.5B** from
[Portfolio Project 2](https://github.com/), served locally via **Ollama**.
The model is a single swappable setting — see [SWAP_MODEL.md](SWAP_MODEL.md).

> **Current status (honest):** Stages 1–4 are built and verified offline.
> The model backend is wired but Ollama / the real GGUF are not connected
> yet, so **no end-to-end run against the real model has happened.** All
> tests so far use a deliberate "fake model" that proves the *loop and
> safety mechanics*, not the model's coding ability. The live run (Stage 5)
> and honest format-following numbers come after the model is loaded.

---

## What it does

1. You give it a goal in plain English.
2. It sends the goal + tool descriptions + a strict reply format to a
   local model via Ollama.
3. **The loop:** the model proposes **one action** → Q-Dexter runs it
   (read/list happen automatically; write/run wait for your `y`) → the
   result is fed back to the model → repeat → until the model says `done`
   or a step cap is reached.
4. Every step is logged to a transcript file.

## Architecture

```
            ┌─────────────────────────────────────────────┐
   GOAL ───►│                 agent.py                     │
            │           (the loop / orchestrator)          │
            └───┬───────────┬──────────┬───────────┬───────┘
                │           │          │           │
         prompt.py     model_backend  parser.py   safety.py
        (instructions   .py  (Ollama   (reads the  (approval gate +
         + format)       brain socket)  reply)      destructive guard)
                │                          │           │
                └──────────────► tools.py ◄┘           │
                          (the 4 sandboxed "hands")     │
                                    │                   │
                              workspace/ (sandbox)  transcript.py (logs)
```

| File | Role (plain English) |
|---|---|
| `config.py` | The **one** place the model name lives (the swap slot). |
| `model_backend.py` | The **only** file that talks to a model (Ollama). |
| `prompt.py` | The instructions + exact reply format sent to the model. |
| `parser.py` | Turns the model's reply into one action; refuses to guess. |
| `tools.py` | The four hands: list / read / write / run — all sandboxed. |
| `safety.py` | The `y/N` approval gate + the destructive-command guard. |
| `transcript.py` | Logs every step to `logs/run_<timestamp>.log`. |
| `agent.py` | The loop that ties it together + the `qdex` command line. |
| `fake_model.py` | A test-only stand-in model (a crash-test dummy). |

**Swappable brain:** only `model_backend.py` reads the model name, and it
reads it from `config.AGENT_MODEL`. Swapping models never touches the loop
or the tools.

## The action format (the contract)

The model must reply with **exactly one** of these blocks, nothing else:

```
ACTION: list_directory
PATH: <relative path>

ACTION: read_file
PATH: <relative path>

ACTION: write_file
PATH: <relative path>
CONTENT:
<<<
...file content...
>>>

ACTION: run_command
COMMAND: <shell command>

ACTION: done
SUMMARY: <one-line summary>
```

If the reply doesn't match, Q-Dexter does **not** guess. It asks the model
to reformat, retries up to 2 times, then stops and shows you the raw
output rather than acting on a guess.

## The safety design (non-negotiable)

- **Approval before action.** `write_file` and `run_command` never execute
  without an explicit `y`. **Default is No. Empty input is No.**
- **Full disclosure.** The exact file content or command is shown in full
  before you're asked.
- **Extra guard for destructive commands.** Anything matching a destructive
  pattern (`rm`, `del`, `format`, `dd`, `git reset --hard`, force-push, …)
  requires you to type the full word **`yes`**, not just `y`.
- **Sandboxed hands.** `read_file`/`write_file`/`list_directory` are locked
  to one folder; `..` tricks and absolute paths are blocked. `run_command`
  runs *in* the sandbox and is gated by your approval.
- **Step cap.** Default 15 actions, then it stops and reports — never an
  infinite loop.
- **Everything logged.** Every proposed action, approval decision, and
  result is written to a transcript.

## Usage

```bash
# Run a goal (you'll be asked to approve any write or command):
python agent.py --dir workspace --goal "create hello.py that prints hello, then run it"

# Or run with no goal and it will ask you:
python agent.py --dir workspace
```

Options: `--dir` (sandbox folder, default `workspace`), `--goal`,
`--max-steps` (default 15).

## Tests (all run offline, no model needed)

```bash
python test_tools.py          # the 4 hands + sandbox-escape blocking
python test_model_backend.py  # backend fails gracefully with no Ollama
python test_agent.py          # loop + approval gate + destructive guard + step cap
```

## Honest limitations

- The brain is a **~1.5B** model. It is suited to **short, well-scoped**
  steps, not long, deeply complex multi-step reasoning. It is **not** a
  Claude/GPT-class agent and isn't trying to be.
- A small model **may break the strict `ACTION:` format**. Q-Dexter handles
  this safely (retry, then surface — never guess), and the failure rate
  will be reported honestly once measured against the real model. That is a
  legitimate finding about the limits of small agentic models, not a bug to
  hide.
- No benchmark or success-rate numbers are claimed here until they are
  actually measured.

## Roadmap

- [x] Stage 1 — Tool layer (sandboxed hands)
- [x] Stage 2 — Swappable model backend
- [x] Stage 3 — Agent loop
- [x] Stage 4 — Safety gate + logging
- [ ] Stage 5 — Live end-to-end run with the real GGUF (needs Ollama)
- [x] Stage 6 — Model-swap guide ([SWAP_MODEL.md](SWAP_MODEL.md))
- [x] Stage 7 — This README
