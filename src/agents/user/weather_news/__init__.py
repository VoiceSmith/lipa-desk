"""Weather and news: "what's the weather?", "will it rain tomorrow?", "what's the news?", "tech news".

  SKILL.md   its tools, examples and its only sites (Open-Meteo, BBC News's feeds)
  rules.py   the Simple rules
  tools.py   asks the sites and says it
  ui/        its settings page (city, °C or °F, which news, how many) and icon
"""
from .tools import SKILLS, WeatherNews

__all__ = ["SKILLS", "WeatherNews"]
