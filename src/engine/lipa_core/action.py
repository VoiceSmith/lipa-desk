"""What the brain understood, for an agent to do: a tool from its SKILL.md and that tool's arguments."""
from dataclasses import dataclass


@dataclass
class Action:
    """What the brain understood, for an agent to do."""
    kind: str         # the agent's own words, e.g. YouTube: open | play | search | control | mode
    target: str = ""  # what it acts on: the song, what to search, which control...
    style: str = ""   # how, when it matters: YouTube's play "lyrics" or "video" this once
