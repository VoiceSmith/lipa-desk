"""Brains: what understands what you say. Each fits ports.Brain, so one can replace another without the ears, the mouth or
the skills knowing (Settings: Brain).

  rules  simple rules (rules.py): instant, always ready, the default
  qwen   the rules first, then the small Qwen model (qwen.py) for what they miss; downloads once when chosen
"""
from pathlib import Path

from ..youtube.commands import Action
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

    async def understand(self, text: str) -> "Action | None":
        return await self.rules.understand(text) or await self.model.understand(text)


def make_brains(models: Path) -> dict:
    """Every brain this computer can run, by its Settings name."""
    rules = Rules()
    brains = {"rules": rules}
    if qwen.available():  # Apple Silicon (mlx)
        brains["qwen"] = RulesThenModel(rules, qwen.Qwen(models))
    return brains
