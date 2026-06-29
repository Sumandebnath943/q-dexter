"""
Q-Dexter (qdex) -- Stage 2: the model backend (the "brain socket").

A thin wrapper around Ollama's local chat API. It is the ONLY file that
talks to a model. The loop hands it a conversation and gets back raw
text -- it neither parses nor judges that text. Swapping models means
editing config.AGENT_MODEL, never this file.

Uses only Python's standard library (no pip installs needed).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import config


class ModelError(Exception):
    """Raised when we cannot get a reply from the model/Ollama."""


class OllamaModel:
    """Talks to a local Ollama model named in config.AGENT_MODEL."""

    def __init__(self, model: str | None = None, host: str | None = None):
        # Default to the config values; arguments are only for testing.
        self.model = model or config.AGENT_MODEL
        self.host = (host or config.OLLAMA_HOST).rstrip("/")

    def chat(self, messages: list[dict]) -> str:
        """Send the running conversation, return the model's raw reply text.

        `messages` is a list like:
            [{"role": "system", "content": "..."},
             {"role": "user", "content": "..."},
             {"role": "assistant", "content": "..."}, ...]
        """
        url = f"{self.host}/api/chat"
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,              # one whole reply, not a token stream
            "options": config.MODEL_OPTIONS,
        }
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"}
        )

        try:
            with urllib.request.urlopen(
                request, timeout=config.REQUEST_TIMEOUT_SECONDS
            ) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as e:
            # Almost always: Ollama isn't installed/running yet.
            raise ModelError(
                f"Could not reach Ollama at {self.host}. "
                f"Is Ollama installed and running? (details: {e})"
            ) from e
        except json.JSONDecodeError as e:
            raise ModelError(f"Ollama sent a reply we couldn't read: {e}") from e

        # Ollama's chat reply shape: {"message": {"content": "..."}, ...}
        message = body.get("message", {})
        content = message.get("content")
        if content is None:
            raise ModelError(f"No content in Ollama's reply: {body}")
        return content
