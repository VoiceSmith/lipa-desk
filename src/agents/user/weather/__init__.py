"""Weather: "what's the weather?", "will it rain tomorrow?", "weather in London".

  SKILL.md   its tools, examples and its only sites (Open-Meteo)
  rules.py   the Simple rules
  tools.py   asks Open-Meteo and says it
  ui/        its settings page (city, °C or °F) and icon
"""
from .tools import SKILLS, Weather

__all__ = ["SKILLS", "Weather"]
