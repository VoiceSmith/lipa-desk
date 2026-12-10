"""The clock agent: "what time is it?", "what's the date?", "what day is it?". A system agent, always on, offline.

  SKILL.md   its tools and examples (no site, no model: its Simple rules know every way it is asked)
  rules.py   the Simple rules
  tools.py   says the time, the date, the day
  ui/        its settings page (12 or 24 hours) and icon
"""
from .tools import SKILLS, Clock

__all__ = ["SKILLS", "Clock"]
