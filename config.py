"""
Q-Dexter (qdex) -- the ONE place model settings live.

This is the "swappable brain" slot. Today it points at a placeholder
name; once your fine-tuned GGUF is imported into Ollama, you change
AGENT_MODEL here and NOTHING else in the project needs to change.

No other file in this project is allowed to name a model directly --
they all ask config. That is the whole point.
"""

# ---- THE SWAP SLOT --------------------------------------------------
# The name Ollama knows your model by (what `ollama list` would show).
# Placeholder for now; becomes your imported GGUF model name in Stage 6.
AGENT_MODEL = "qdex"
# ---------------------------------------------------------------------

# Where Ollama listens on this machine. Default Ollama install uses this.
OLLAMA_HOST = "http://localhost:11434"

# Settings passed to the model each call. Low temperature keeps the
# model disciplined about following the strict ACTION: format.
MODEL_OPTIONS = {
    "temperature": 0.2,
}

# Safety: most turns the model takes before the agent stops and reports
# back, so it can never loop forever. (Stage 0 decision: 15.)
MAX_STEPS = 15

# How long to wait for the model to answer one turn, in seconds.
REQUEST_TIMEOUT_SECONDS = 120
