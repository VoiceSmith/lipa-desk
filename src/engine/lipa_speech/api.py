"""The ear and the mouth, for your own code: speech to text and text to speech, on this computer.

As function calls (Python, no app needed; the models download on first use, like the app's):

    from lipa_speech.api import hear, speak
    text = hear("question.wav")                # or WAV bytes
    wav = speak("Hello! How can I help?")      # WAV bytes; speak(text, voice="male", to="hello.wav") saves it

Over HTTP, while lipa.live desktop runs (any language; only from this computer):

    curl -X POST --data-binary @question.wav http://127.0.0.1:8045/lipa-speech/hear          -> {"text": "..."}
    curl -X POST -d '{"text": "Hello"}' http://127.0.0.1:8045/lipa-speech/speak -o hello.wav  -> a WAV file

Audio in: WAV, 16-bit, any sample rate, mono or stereo. Audio out: WAV, 16-bit mono (24 kHz with Kokoro).
"""
import io
import os
import threading
import wave
from pathlib import Path

import numpy as np

from .voice.turns import RATE

_lock = threading.Lock()
_parts: dict = {}


def wav_to_samples(data: bytes) -> np.ndarray:
    """16 kHz mono float32 in -1..1, what Whisper hears, from 16-bit WAV bytes."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            if w.getsampwidth() != 2:
                raise ValueError("Send 16-bit WAV audio")
            rate, channels, frames = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    except (wave.Error, EOFError) as e:
        raise ValueError(f"Send 16-bit WAV audio ({e})") from None
    x = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768
    if channels > 1:
        x = x.reshape(-1, channels).mean(axis=1)
    if rate != RATE and len(x):
        x = np.interp(np.arange(0, len(x), rate / RATE), np.arange(len(x)), x).astype(np.float32)
    return x


def samples_to_wav(pcm: bytes, rate: int) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return out.getvalue()


def _part(name: str):
    """The ear or the mouth, loaded once (and downloaded the first time)."""
    with _lock:
        if name not in _parts:
            from .voice.ear import make_ear
            from .voice.mouth import make_mouth
            cache = Path(os.environ.get("SPEECH_CACHE", Path.home() / ".lipa-speech"))
            part = (make_ear if name == "ear" else make_mouth)(cache)
            part.load()
            _parts[name] = part
        return _parts[name]


def hear(audio: "str | Path | bytes", ear=None) -> str:
    """What was said in a WAV file (a path, or its bytes), as text. English."""
    data = audio if isinstance(audio, bytes) else Path(audio).read_bytes()
    return (ear or _part("ear")).hear(wav_to_samples(data))


def speak(text: str, voice: str = "female", to: "str | Path | None" = None, mouth=None) -> bytes:
    """The text spoken (voice: female or male), as WAV bytes; saved to `to` too when given."""
    if not text.strip():
        raise ValueError("Give some text to speak")
    pcm, rate = (mouth or _part("mouth")).speak(text.strip(), voice)
    wav = samples_to_wav(pcm, rate)
    if to:
        Path(to).write_bytes(wav)
    return wav
