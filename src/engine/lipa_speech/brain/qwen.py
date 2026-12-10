"""A small model brain, for what the rules miss ("put some jazz on", "I want to watch something about volcanoes").

Qwen2.5 0.5B Instruct (the default), Gemma 3 270M, or your own from Hugging Face. Two ways to run it (runner):
  mlx   Apple's MLX, on Apple Silicon (mlx-lm, the [smart] extra): fastest on a Mac
  gguf  llama.cpp (llama-cpp-python): Windows, Linux, and Macs that choose it
It downloads once, when it is chosen in Settings.
It knows no agent itself: each agent's Skills say when to ask it (cues), what to tell it (prompt) and how to read its answer
(parse). It is only asked when an agent's cues match, and never about a question for the business (words.is_question),
so those reach the lipa agent at once.
"""
import asyncio
from pathlib import Path

from ..models import fetch, fetch_gguf, known
from lipa_core import Action, Skills
from lipa_core.skill import chosen, together
from lipa_core.words import is_question


class Qwen:
    """Fits ports.Brain. state: off, loading (downloading the first time), ready, failed."""

    name, MODEL = "Qwen2.5 0.5B", "qwen"  # models/models.json

    def __init__(self, models: Path, skills: "list[Skills]", repo: str = "", key: str = "qwen", runner: str = "mlx"):
        """key: which of models/models.json's small models (qwen, gemma); repo: your own instead, a Hugging Face model id
        (MLX form for mlx, a repository with a .gguf file for gguf); runner: mlx or gguf."""
        self.models, self.skills, self.model, self.lock = models, skills, None, asyncio.Lock()
        self.state, self.error, self.repo, self.MODEL, self.runner = "off", "", repo, key, runner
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
        if self.runner == "gguf":
            from llama_cpp import Llama
            path = self.own_file() if self.repo else fetch_gguf(self.MODEL, self.models)  # models/models.json: gguf
            self.model = Llama(model_path=str(path), n_ctx=2048, verbose=False)
            return
        from mlx_lm import load  # The [smart] extra
        self.model = load(str(self.own_folder() if self.repo else fetch(self.MODEL, self.models)))  # models/models.json

    def own_file(self) -> Path:
        """Your own model's GGUF file, downloading it the first time: from its repository, the 8-bit file if there is one,
        else the 4-bit one, else the first .gguf."""
        same = known(self.repo, gguf=True)
        if same:  # One of the dropdown's models: its copy, not a second one
            return fetch_gguf(same, self.models)
        folder = self.models / "own-gguf" / self.repo.replace("/", "--")
        done = folder / ".complete"
        if done.exists():
            return folder / done.read_text().strip()
        from huggingface_hub import HfApi, hf_hub_download
        files = [f for f in HfApi().list_repo_files(self.repo) if f.lower().endswith(".gguf") and "mmproj" not in f.lower()]
        if not files:
            raise RuntimeError(f"{self.repo} has no .gguf file: choose a GGUF model, or MLX in Settings")
        pick = next((f for want in ("q8_0", "q4_k_m", "q4_0") for f in files if want in f.lower()), sorted(files)[0])
        hf_hub_download(self.repo, pick, local_dir=str(folder))
        done.write_text(pick)
        return folder / pick

    def own_folder(self) -> Path:
        """Your own model's folder, downloading it from Hugging Face the first time."""
        same = known(self.repo)
        if same:  # One of the dropdown's models: its copy, not a second one
            return fetch(same, self.models)
        folder = self.models / "own" / self.repo.replace("/", "--")
        if not (folder / ".complete").exists():
            from huggingface_hub import snapshot_download  # Comes with mlx-lm
            snapshot_download(self.repo, local_dir=str(folder))
            (folder / ".complete").touch()
        return folder

    def ask(self, prompt: str, tokens: int = 48) -> str:
        if self.runner == "gguf":
            out = self.model.create_chat_completion(messages=[{"role": "user", "content": prompt}], max_tokens=tokens, temperature=0)
            return out["choices"][0]["message"]["content"] or ""
        from mlx_lm import generate
        model, tokenizer = self.model
        prompt = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True, tokenize=False)
        return generate(model, tokenizer, prompt=prompt, max_tokens=tokens, verbose=False)

    async def write(self, prompt: str, longest: int = 200) -> str:
        """Text for an agent (lipa_core.Host.write), at most longest letters, cut at a sentence's end; "" if it can't."""
        if not await self.prepare():
            return ""
        async with self.lock:
            out = await asyncio.to_thread(self.ask, prompt, longest // 3 + 16)  # A token is about 4 letters: room to finish
        return fit(out, longest)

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


def fit(text: str, longest: int) -> str:
    """A model's text, tidied: one paragraph, no quotes around it, cut at the last sentence end that fits."""
    text = " ".join(text.split()).strip().strip('"“”').strip()
    if len(text) <= longest:
        return text
    cut = text[:longest]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "), cut.rfind("."), cut.rfind("!"), cut.rfind("?"))
    return cut[:end + 1] if end > longest // 2 else cut[:cut.rfind(" ")].rstrip(",;:") if " " in cut else cut


def runners() -> "list[str]":
    """How models can run on this computer: mlx (Apple Silicon, with mlx-lm) and gguf (with llama.cpp), best first."""
    found = []
    for runner, module in (("mlx", "mlx_lm"), ("gguf", "llama_cpp")):
        try:
            __import__(module)
            found.append(runner)
        except Exception:  # Not installed, or its library doesn't load here
            pass
    return found


def available() -> bool:
    return bool(runners())
