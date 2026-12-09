"""Mouth: Kokoro (kokoro-onnx), a small natural English voice. Its model files download once, on first use (models/models.json)."""
from pathlib import Path

import numpy as np

from ..models import fetch

FILES = ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")
VOICES = {"female": "af_heart", "male": "am_michael"}


class Kokoro:
    MODEL = "kokoro"  # models/models.json

    def __init__(self, cache: Path):
        self.models, self._k = cache / "models", None

    def load(self) -> None:
        if self._k is None:
            folder = fetch("kokoro", self.models)
            from kokoro_onnx import Kokoro as K
            self._k = K(str(folder / FILES[0]), str(folder / FILES[1]))

    def speak(self, text: str, voice: str = "female") -> "tuple[bytes, int]":
        self.load()
        samples, rate = self._k.create(text, voice=VOICES.get(voice, VOICES["female"]), speed=1.0, lang="en-us")
        return (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes(), int(rate)


def make_mouth(cache: Path):
    return Kokoro(cache)
