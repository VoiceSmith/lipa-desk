"""Brains: what understands what you say. Each fits ports.Brain, so one can replace another without the ears, the mouth or
the agents knowing (Settings: Brain). A brain knows no agent's words itself: the agents' Skills teach it.

  rules  simple rules (rules.py): instant, always ready, the default
  qwen   the rules first, then the small Qwen model (qwen.py) for what they miss; downloads once when chosen
  gemma  the same with Gemma 3 270M instead of Qwen
  own    the same with your own model from Hugging Face (an MLX one), set in Settings
"""
from pathlib import Path

from lipa_core import Action, Skills
from . import qwen
from .rules import Rules


class RulesThenModel:
    """The rules answer what they know at once; the model only what they miss. Ready when the model is."""

    def __init__(self, rules, model):
        self.rules, self.model, self.name = rules, model, model.name

    @property
    def state(self) -> str:
        return self.model.state

    @property
    def error(self) -> str:
        return self.model.error

    async def prepare(self) -> bool:
        return await self.model.prepare()

    async def understand(self, text: str, skills: "list[Skills] | None" = None) -> "Action | None":
        return await self.rules.understand(text, skills) or await self.model.understand(text, skills)

    async def choose(self, text: str, skills: "list[Skills]") -> "tuple[str, Action] | None":
        """The agents' rules were asked first (their claims); this is only for the maybes: the model, once."""
        return await self.model.choose(text, skills)


def make_brains(models: Path, skills: "list[Skills]", own: str = "") -> dict:
    """Every brain this computer can run, by its Settings name, taught by the agents' skills. own: your own model's id."""
    rules = Rules(skills)
    brains = {"rules": rules}
    if qwen.available():  # Apple Silicon (mlx)
        brains["qwen"] = RulesThenModel(rules, qwen.Qwen(models, skills))
        brains["gemma"] = RulesThenModel(rules, qwen.Qwen(models, skills, key="gemma"))
        if own:
            brains["own"] = RulesThenModel(rules, qwen.Qwen(models, skills, repo=own))
    return brains
