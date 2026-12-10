"""Focused: stops reels and shorts in your browser, and long scrolling on feeds. A user agent, offline, Mac first.

  SKILL.md     its tools (pause, resume) and examples
  rules.py     the Simple rules ("pause focus for 15 minutes")
  watch.py     what it decides from the tabs: pure, tested
  browsers.py  the Mac's browsers, read and changed through AppleScript
  tools.py     the agent: keeps watch every two seconds while on
  ui/          its card, settings page, calm page and icon
"""
from .tools import SKILLS, Focused

__all__ = ["SKILLS", "Focused"]
