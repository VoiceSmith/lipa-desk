"""The Qwen brain's model, for what the rules miss ("put some jazz on", "I want to watch something about volcanoes").

Qwen2.5 0.5B Instruct (about 0.3 GB, Apache-2.0), on Apple Silicon through mlx-lm (the [smart] extra). It downloads once,
when it is chosen in Settings.
It is only asked when the sentence sounds like something for the computer (CUES), so questions for the lipa agent never wait
on it. It only names an action; commands.py checks it and does it.
"""
import asyncio
import json
import re

from pathlib import Path

from ..models import fetch
from ..youtube.commands import Action

CUES = re.compile(r"\b(youtube|song|songs|music|play|playlist|video|videos|watch|listen|put on)\b", re.I)
PROMPT = """You turn a spoken request into one YouTube action, as JSON.
Actions:
{"kind":"open"} to open YouTube
{"kind":"play","target":"<song, artist or video>"}
{"kind":"search","target":"<what to look for>"}
{"kind":"none"} when it is not a request for YouTube.
Reply with the JSON only.
Request: put some relaxing jazz on
{"kind":"play","target":"relaxing jazz"}
Request: I want to watch something about volcanoes
{"kind":"search","target":"volcanoes"}
Request: what time do you close on Sunday
{"kind":"none"}
Request: """


class Qwen:
    """Fits ports.Brain. state: off, loading (downloading the first time), ready, failed."""

    name, MODEL = "Qwen2.5 0.5B", "qwen"  # models/models.json

    def __init__(self, models: Path):
        self.models, self.model, self.lock = models, None, asyncio.Lock()
        self.state, self.error = "off", ""

    async def prepare(self) -> bool:
        """Downloads the model the first time and loads it; True once it is ready."""
        async with self.lock:
            if self.model is None:
                self.state, self.error = "loading", ""
                try:
                    await asyncio.to_thread(self.load)
                except Exception as e:  # No internet for the first download, a full disk...
                    self.state, self.error = "failed", str(e) or type(e).__name__
                    return False
            self.state = "ready"
            return True

    def load(self) -> None:
        from mlx_lm import load  # The [smart] extra
        self.model = load(str(fetch("qwen", self.models)))  # models/models.json

    def ask(self, text: str) -> str:
        from mlx_lm import generate
        model, tokenizer = self.model
        prompt = tokenizer.apply_chat_template([{"role": "user", "content": PROMPT + text}], add_generation_prompt=True, tokenize=False)
        return generate(model, tokenizer, prompt=prompt, max_tokens=48, verbose=False)

    async def understand(self, text: str) -> "Action | None":
        if not CUES.search(text):
            return None
        if not await self.prepare():
            return None
        async with self.lock:
            out = await asyncio.to_thread(self.ask, text)
        return parse(out)


def parse(out: str) -> "Action | None":
    m = re.search(r"\{.*?\}", out, re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        return None
    kind, target = d.get("kind"), str(d.get("target") or "").strip().lower()
    if kind == "open":
        return Action("open")
    if kind not in ("play", "search") or not target or len(target) > 80:
        return None
    return Action(kind, target)


def available() -> bool:
    try:
        import mlx_lm  # noqa: F401
        return True
    except ImportError:
        return False
