"""The clock's Simple rules: plain questions for the time, the date and the day, and nothing else."""
import re

from lipa_core import Action
from lipa_core.words import WAKE, clean

ASK = r"^(?:(?:do you know|can you tell me|tell me)\s+)?"
TIME = re.compile(ASK + r"(?:what(?:'s| is)\s+the\s+time|what\s+time\s+(?:is\s+it|it\s+is)|the\s+time|time)"
                  r"(?:\s+(?:now|right now|please|here))?$")
DATE = re.compile(ASK + r"(?:what(?:'s| is)\s+(?:the\s+date|today's date|the date today)|what\s+date\s+is\s+(?:it|today)"
                  r"|today's\s+date|the\s+date)(?:\s+(?:today|now|please))?$")
DAY = re.compile(ASK + r"(?:what|which)(?:'s| is)?\s+(?:the\s+)?day(?:\s+(?:is\s+it|is\s+today|it\s+is|today))?(?:\s+today)?$")


def understand(text: str) -> "Action | None":
    woke = WAKE.match(text)
    t = clean(text[woke.end():] if woke else text).replace("’", "'")
    for kind, pattern in (("time", TIME), ("date", DATE), ("day", DAY)):
        if pattern.match(t):
            return Action(kind)
    return None
