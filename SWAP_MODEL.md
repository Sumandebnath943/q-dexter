# Swapping in the real fine-tuned model

Q-Dexter is built so the "brain" is a single swappable setting. This file
is the exact recipe for pointing it at your fine-tuned Qwen2.5-Coder-1.5B
GGUF once it is exported and loaded into Ollama.

## The one value you change

In [`config.py`](config.py):

```python
AGENT_MODEL = "qdex"   # <- change this to your Ollama model name
```

**That is the only line in the whole project that picks the model.** No
loop code, tool code, or prompt code names a model. Change it here, done.

---

## Step-by-step

### 1. Install Ollama (once)
Download from <https://ollama.com/download>, run the installer.
Low on C: drive space? Tell Ollama to store models on D: first:
set a system environment variable `OLLAMA_MODELS = D:\ollama-models`,
then restart Ollama. The program stays on C:; the big model files go to D:.

### 2. Import your GGUF into Ollama
Put your GGUF somewhere (e.g. `D:\project\q-dexter-agent\model\qdex.gguf`),
then create a small text file named `Modelfile` next to it containing:

```
FROM ./qdex.gguf
```

Then register it with Ollama (run this in the folder with the Modelfile):

```
ollama create qdex -f Modelfile
```

Confirm it's there:

```
ollama list          # you should see "qdex" in the list
```

> Qwen2.5-Coder uses the ChatML prompt format. Ollama applies the model's
> built-in chat template automatically, so the message format Q-Dexter
> already sends will work. If replies look malformed, see "If the format
> breaks" below — you can add a `TEMPLATE` line to the Modelfile.

### 3. Point Q-Dexter at it
Set `AGENT_MODEL = "qdex"` in `config.py` (it already says `"qdex"`, so if
you named the Ollama model `qdex` in step 2, there is nothing to change).

### 4. Re-run the Stage 5 end-to-end test
```
python agent.py --dir workspace --goal "create a Python script that prints the first 10 Fibonacci numbers, save it, then run it"
```
Approve the write and the run when prompted. Watch whether the agent
completes the task end to end.

---

## Verification checklist (do this after the swap)

- [ ] `ollama list` shows your model.
- [ ] `python test_tools.py`, `test_model_backend.py`, `test_agent.py` still pass.
- [ ] The Stage 5 goal above runs all the way to `done`.
- [ ] **Does the model reliably follow the `ACTION:` format?** Note how
      often it breaks format (the transcript in `logs/` records every raw
      reply — count the `FORMAT ERROR` entries).
- [ ] The approval gate still fires on the write and the run.
- [ ] A destructive command (e.g. ask it to delete a file) triggers the
      extra "type yes" guard.

## If the format breaks (expected, and fine to report)

A 1.5B model may not always produce a clean `ACTION:` block. That is a
real, honest finding — not something to hide. If it happens often:

1. **Lower temperature** further in `config.py` (`MODEL_OPTIONS`),
   e.g. `0.0`, to make the model more deterministic.
2. **Tighten the system prompt** in `prompt.py` — add a one-shot example
   of a correct reply, and repeat "reply with ONLY the block."
3. **Add a `TEMPLATE`/`SYSTEM` line** to the Ollama Modelfile to bias it.
4. If it still struggles, **record the failure rate honestly** in the
   README. "The 1.5B model followed the format X% of the time" is a
   legitimate portfolio result about the limits of small agentic models.
