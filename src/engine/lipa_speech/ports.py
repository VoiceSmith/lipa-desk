"""What a call needs: ears, a mouth and a brain. A new backend is one class that fits, plus a line where it is made."""
from typing import AsyncIterator, Protocol

import numpy as np


class Ear(Protocol):
    def load(self) -> None: ...

    def hear(self, audio: np.ndarray) -> str:
        """16 kHz float32 mono speech -> the English words in it ('' for none)."""


class Mouth(Protocol):
    def load(self) -> None: ...

    def speak(self, text: str, voice: str = "female") -> "tuple[bytes, int]":
        """Text -> (16-bit mono PCM, sample rate)."""


class Brain(Protocol):
    def reply(self, messages: "list[dict]") -> AsyncIterator[str]:
        """The conversation so far ({role: user | assistant, text}) -> the answer, in pieces as they come."""
