"""
Q-Dexter (qdex) -- a FAKE model for offline testing only.

It implements the same .chat(messages) interface as the real Ollama
backend, but instead of thinking, it just returns pre-written replies
from a list, in order. This lets us prove the loop + safety gate work
without any model installed.

This is NOT a brain. It is a crash-test dummy.
"""

from __future__ import annotations


class ScriptedModel:
    """Returns queued replies one at a time, ignoring the conversation."""

    def __init__(self, replies: list[str], name: str = "scripted-fake"):
        self._replies = list(replies)
        self._i = 0
        self.model = name  # so the loop can print a model name

    def chat(self, messages) -> str:
        if self._i >= len(self._replies):
            # Ran out of script -> behave like a model that just says done,
            # so a test can never hang.
            return "ACTION: done\nSUMMARY: scripted replies exhausted"
        reply = self._replies[self._i]
        self._i += 1
        return reply
