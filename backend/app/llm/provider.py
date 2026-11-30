"""LLM provider abstraction.

Route handlers depend on this protocol, never on a vendor SDK, so the
model vendor can be swapped and tests run offline with FakeLLMProvider.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class Completion:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLMProvider(Protocol):
    def complete(self, system: str, prompt: str, max_tokens: int = 1024) -> Completion: ...


class FakeLLMProvider:
    """Deterministic provider for tests and local development without an API key."""

    def __init__(self, reply: str = "This is a fake answer."):
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, prompt: str, max_tokens: int = 1024) -> Completion:
        self.calls.append((system, prompt))
        return Completion(text=self.reply, input_tokens=len(prompt) // 4, output_tokens=10)
