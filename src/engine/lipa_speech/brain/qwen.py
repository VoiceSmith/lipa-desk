"""The Qwen brain's model, for what the rules miss ("put some jazz on", "I want to watch something about volcanoes").

Qwen2.5 0.5B Instruct (about 0.3 GB, Apache-2.0), on Apple Silicon through mlx-lm (the [smart] extra). It downloads once,
when it is chosen in Settings.
It knows no agent itself: each agent's Skills say when to ask it (cues), what to tell it (prompt) and how to read its answer
(parse). It is only asked when an agent's cues match, and never about a question for the business (words.is_question),
so those reach the lipa agent at once.
"""
import asyncio
from pathlib import Path

from ..models import fetch
from lipa_core import Action, Skills
from lipa_core.skill import chosen, together
from lipa_core.words import is_question


class Qwen:
    """Fits ports.Brain. state: off, loading (downloading the first time), ready, failed."""

    name, MODEL = "Qwen2.5 0.5B", "qwen"  # models/models.json

    def __init__(self, models: Path, skills: "list[Skills]", repo: str = "", key: str = "qwen"):
        """key: which of models/models.json's small models (qwen, gemma); repo: your own instead, a Hugging Face model id in
        MLX form (mlx-community/...)."""
        self.models, self.skills, self.model, self.lock = models, skills, None, asyncio.Lock()
        self.state, self.error, self.repo, self.MODEL = "off", "", repo, key
        if repo:
            self.name = repo.split("/")[-1]
        elif key != "qwen":
            from ..models import manifest
            self.name = manifest()[key]["name"]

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
        self.model = load(str(self.own_folder() if self.repo else fetch(self.MODEL, self.models)))  # models/models.json

    def own_folder(self) -> Path:
        """Your own model's folder, downloading it from Hugging Face the first time."""
        folder = self.models / "own" / self.repo.replace("/", "--")
        if not (folder / ".complete").exists():
            from huggingface_hub import snapshot_download  # Comes with mlx-lm
            snapshot_download(self.repo, local_dir=str(folder))
            (folder / ".complete").touch()
        return folder

    def ask(self, prompt: str) -> str:
        from mlx_lm import generate
        model, tokenizer = self.model
        prompt = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True, tokenize=False)
        return generate(model, tokenizer, prompt=prompt, max_tokens=48, verbose=False)

    async def understand(self, text: str, skills: "list[Skills] | None" = None) -> "Action | None":
        """skills: only these agents' (the agent asking); default every one it was taught."""
        if is_question(text):  # For the lipa agent: a model this small takes "Do you play live music?" for a command
            return None
        for skill in skills or self.skills:
            if not skill.model or not skill.cues.search(text):  # Nothing a model may name, or not worth asking
                continue
            if not await self.prepare():
                return None
            async with self.lock:
                out = await asyncio.to_thread(self.ask, skill.prompt + text)
            action = skill.parse(out)
            if action:
                return action
        return None


    async def choose(self, text: str, skills: "list[Skills]") -> "tuple[str, Action] | None":
        """The agents that said maybe -> which one, and what it should do: one question to the model for all of them."""
        if is_question(text):
            return None
        skills = [s for s in skills if s.model and s.cues.search(text)]
        if not skills or not await self.prepare():
            return None
        prompt = skills[0].prompt if len(skills) == 1 else together(skills)  # One agent: its own prompt, as it was taught
        async with self.lock:
            out = await asyncio.to_thread(self.ask, prompt + text)
        if len(skills) == 1:
            action = skills[0].parse(out)
            return (skills[0].name, action) if action else None
        return chosen(skills, out)


def available() -> bool:
    try:
        import mlx_lm  # noqa: F401
        return True
    except ImportError:
        return False
