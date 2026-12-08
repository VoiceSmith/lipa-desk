"""Turn taking: when a caller started and finished a sentence, from 16-bit mono PCM at 16 kHz (what lipa's widget sends)."""
import numpy as np

RATE = 16000


def pcm16_to_float(pcm: bytes) -> np.ndarray:
    return np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0


class Turns:
    """Feed it pieces of audio; it hands back one whole utterance once the speaker pauses. `talking` turns True as speech
    starts (for barge-in). Loudness is judged against the room's own noise, which it keeps learning while nobody speaks."""

    def __init__(self, end_silence: float = 0.7, min_speech: float = 0.25, max_seconds: float = 20.0, floor: float = 0.004,
                 min_level: float = 0.012):
        self.end_silence, self.min_speech, self.max_seconds = end_silence, min_speech, max_seconds
        self.floor, self.min_level = floor, min_level
        self.reset()

    def reset(self) -> None:
        self.parts: list[np.ndarray] = []
        self.voiced = self.quiet = 0.0
        self.talking = False
        self.lead: list[np.ndarray] = []  # A moment from just before speech, so the first word isn't clipped

    def feed(self, x: np.ndarray) -> "np.ndarray | None":
        if len(x) == 0:
            return None
        seconds = len(x) / RATE
        loud = float(np.sqrt(np.mean(np.square(x))))
        speech = loud > max(self.min_level, self.floor * 3.0)
        if not self.talking:
            if not speech:
                self.floor = 0.95 * self.floor + 0.05 * loud  # Learn the room while it's quiet
                self.lead.append(x)
                while sum(len(p) for p in self.lead) > RATE * 0.3:
                    self.lead.pop(0)
                return None
            self.talking, self.parts = True, list(self.lead)
        self.parts.append(x)
        if speech:
            self.voiced, self.quiet = self.voiced + seconds, 0.0
        else:
            self.quiet += seconds
        if self.quiet >= self.end_silence or sum(len(p) for p in self.parts) / RATE >= self.max_seconds:
            out = np.concatenate(self.parts) if self.voiced >= self.min_speech else None
            self.reset()
            return out  # None: a cough or a knock, not words
        return None
