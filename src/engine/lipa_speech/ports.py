"""The engine's parts: ears, a mouth and a brain, all on this computer, plus the chat of a connected lipa agent (online).
A new backend is one class that fits, plus a line where it is made (voice/ear.py make_ear, voice/mouth.py make_mouth,
brain/__init__.py make_brains). Agents (src/agents) teach the brain through their SKILL.md (lipa_core) and get back Actions."""
from typing import AsyncIterator, Protocol

import numpy as np

from lipa_core import Action


class Ear(Protocol):
    def load(self) -> None: ...

    def hear(self, audio: np.ndarray, hint: str = "") -> str:
        """16 kHz float32 mono speech -> the English words in it ('' for none). hint: words it may hear, spelled right
        (the wake word, as "Talking to Lipa.": Whisper alone hears "Lipa" as "Leap a")."""


class Mouth(Protocol):
    def load(self) -> None: ...

    def speak(self, text: str, voice: str = "female") -> "tuple[bytes, int]":
        """Text -> (16-bit mono PCM, sample rate)."""


class Brain(Protocol):
    """Understands what was said: an action to do, or None when it isn't one (then it is a question for the connected agent)."""
    name: str
    state: str  # off, loading, ready, failed (a model's first download and load); simple rules are always ready
    error: str

    async def prepare(self) -> bool:
        """Gets ready (downloads and loads a model the first time); True once ready."""

    async def understand(self, text: str, skills: "list | None" = None) -> "Action | None":
        """What was said, as one of the agents' tools; skills: only these agents' (default all it was taught)."""


class Chat(Protocol):
    def reply(self, messages: "list[dict]") -> AsyncIterator[str]:
        """The conversation so far ({role: user | assistant, text}) -> the answer, in pieces as they come."""
