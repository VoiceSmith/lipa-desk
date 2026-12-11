"""Ears: Whisper, English only. Heavy libraries load on first use.

- MlxWhisper: on an Apple Silicon Mac's GPU (mlx-whisper), 2 to 3 times faster than the CPU.
- FasterWhisper: on any CPU (faster-whisper, int8): the English-only model, smaller and more accurate for English.
"""
import platform
from importlib.util import find_spec
from pathlib import Path

import numpy as np

from ..models import fetch

NO_SPEECH = 0.6  # A segment Whisper itself thinks is probably not speech


class MlxWhisper:
    MODEL = "whisper-mac"  # models/models.json

    def __init__(self, cache: Path):
        self.models, self.repo, self._mlx = cache / "models", "", None

    def load(self) -> None:
        if self._mlx is None:
            import mlx_whisper
            self.repo = str(fetch("whisper-mac", self.models))  # models/models.json
            mlx_whisper.transcribe(np.zeros(16000, np.float32), path_or_hf_repo=self.repo, language="en")  # Warms the GPU
            self._mlx = mlx_whisper

    def hear(self, audio: np.ndarray, hint: str = "") -> str:
        self.load()
        out = self._mlx.transcribe(audio.astype(np.float32), path_or_hf_repo=self.repo, language="en",
                                   condition_on_previous_text=False, temperature=0.0, initial_prompt=hint or None)
        return " ".join(s["text"].strip() for s in out.get("segments", []) if s.get("no_speech_prob", 0) < NO_SPEECH).strip()


class FasterWhisper:
    MODEL = "whisper-cpu"

    def __init__(self, cache: Path):
        self.models, self._model = cache / "models", None

    def load(self) -> None:
        if self._model is None:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(str(fetch("whisper-cpu", self.models)), device="cpu", compute_type="int8")

    def hear(self, audio: np.ndarray, hint: str = "") -> str:
        self.load()
        segments, _ = self._model.transcribe(audio, language="en", beam_size=1, vad_filter=True,
                                             condition_on_previous_text=False, temperature=0.0, initial_prompt=hint or None)
        return " ".join(s.text.strip() for s in segments if s.no_speech_prob < NO_SPEECH).strip()


def make_ear(cache: Path, backend: str = ""):
    """mlx on an Apple Silicon Mac that has it, otherwise faster-whisper."""
    mac = platform.system() == "Darwin" and platform.machine() == "arm64" and find_spec("mlx_whisper")
    return (MlxWhisper if backend == "mlx" or (not backend and mac) else FasterWhisper)(cache)
