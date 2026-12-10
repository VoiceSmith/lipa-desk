"""lipa_core: the backbone every agent builds on, beside the engine (lipa_speech) and depending on nothing of it.
The engine uses it to run agents; an agent (src/agents) imports only from here:

  Agent   the contract: subclass it, set SKILL, add one method per tool; handling, checking and doing are inherited (agent.py)
  Action  what the brain understood: a tool and its arguments
  Claim   an agent's answer to "can you?": sure, maybe, no, or hold (the mic is its own)
  runner  runs one agent in its own process, speaking protocol.py with lipa desk
  Skills  an agent's SKILL.md, read and checked (skill.py)
  Store   where its settings are kept (Memory: only while it runs)
  kit/    lipa.js and lipa.css, for its widget.html and settings.html
  Web     its only way to the internet: the sites its SKILL.md lists (web.py)
  words   plain words from what was heard: clean, WAKE, is_question (words.py)
"""
from . import words
from .action import Action, Claim
from .agent import Agent, Host, Memory, Store
from .skill import Skills
from .web import Web

__all__ = ["Action", "Agent", "Claim", "Host", "Memory", "Skills", "Store", "Web", "words"]
