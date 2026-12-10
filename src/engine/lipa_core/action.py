"""What the brain understood, for an agent to do: a tool from its SKILL.md and that tool's arguments."""
from dataclasses import dataclass


@dataclass
class Action:
    """What the brain understood, for an agent to do."""
    kind: str         # the agent's own words, e.g. YouTube: open | play | search | control | mode
    target: str = ""  # what it acts on: the song, what to search, which control...
    style: str = ""   # how, when it matters: YouTube's play "lyrics" or "video" this once


SURE, MAYBE, NO, HOLD = "sure", "maybe", "no", "hold"


@dataclass
class Claim:
    """An agent's answer to "can you?", from its own rules only: no model, no network, nothing done yet.

      sure   its rules know it: action is what it would do
      maybe  only its cue words matched: the engine may ask the model, once, for every maybe agent together
      no     not for it
      hold   the mic is its own (YouTube while music plays): everyone else skips it, unless they were named ("Lipa, ...")
    """
    level: str
    action: "Action | None" = None
    text: str = ""  # What it understood from: the sentence, after its listen()
