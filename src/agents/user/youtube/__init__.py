"""The YouTube agent: "open YouTube", "play lo-fi jazz", "search YouTube for pasta recipes", then "pause", "next", "louder".

It uses lipa_speech (the core: ears, mouth, brain) and adds:
  SKILL.md   what it teaches the brain: its tools, examples, the words worth asking a model about, and its only site
  rules.py   the Simple rules' fast path: patterns for the same tools
  tools.py   does each tool and says what it did (YouTube)
  player.py  where it plays: the browser, or the app's player window
  ui/        its screen: widget.html (its card on the Talk screen), settings.html, preview.json (sample states), icon.svg

Anything that isn't a YouTube command goes to the lipa agent, if one is connected ("Can you open on Sunday?" is a question).
"""
from .player import AppPlayer, BrowserPlayer
from .tools import SAID, SKILLS, YouTube

__all__ = ["SKILLS", "SAID", "AppPlayer", "BrowserPlayer", "YouTube"]
