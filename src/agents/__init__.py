"""Agents: each does one thing on this computer by voice, using lipa_speech (the core engine: ears, mouth, brain).

  system/   part of lipa desk, always on (clock)
  user/     the skills you choose, each can be switched off (youtube)

An agent is a folder with a SKILL.md (what it can do), tools.py (doing it) and, if it likes, ui/ (its own screen). lipa desk
finds every one, runs each in its own process and offers it everything you say.
"""
