"""The clock's Simple rules: plain questions for the time, the date and the day (today, tomorrow or yesterday), and nothing else."""
import re

from lipa_core import Action
from lipa_core.words import WAKE, clean

ASK = r"^(?:(?:do you know|can you tell me|tell me)\s+)?"
TIME = re.compile(ASK + r"(?:what(?:'s| is)\s+the\s+time|what\s+time\s+(?:is\s+it|it\s+is)|the\s+time|time)"
                  r"(?:\s+(?:now|right now|please|here))?$")
WHEN = r"(?:today|tomorrow|yesterday)"
IS = r"(?:'s|\s+is|\s+was|\s+will\s+be)"
DATE = re.compile(ASK + r"(?:what" + IS + r"\s+(?:the\s+date|" + WHEN + r"'s\s+date)|what\s+date\s+(?:is|was|will\s+be)\s+(?:it|" + WHEN + r")"
                  r"|" + WHEN + r"'s\s+date|the\s+date)(?:\s+(?:" + WHEN + r"|now|please))?$")
DAY = re.compile(ASK + r"(?:what|which)" + IS + r"?\s+(?:the\s+)?day(?:\s+of\s+the\s+week)?(?:\s+(?:is\s+it|it\s+is|is|was|will\s+(?:it\s+)?be))?"
                 r"(?:\s+" + WHEN + r")?(?:\s+please)?$")
# The day first: "Tomorrow is what day?", "Today is which date?"
FIRST = ASK + WHEN + r"\s+(?:is|was|will\s+be)\s+(?:what|which)\s+"
DATE_FIRST = re.compile(FIRST + r"date(?:\s+please)?$")
DAY_FIRST = re.compile(FIRST + r"day(?:\s+of\s+the\s+week)?(?:\s+please)?$")
OTHER_DAY = re.compile(r"\b(tomorrow|yesterday)\b")


def understand(text: str) -> "Action | None":
    woke = WAKE.match(text)
    t = clean(text[woke.end():] if woke else text).replace("’", "'")
    for kind, pattern in (("time", TIME), ("date", DATE), ("date", DATE_FIRST), ("day", DAY), ("day", DAY_FIRST)):
        found = pattern.match(t)
        if found:
            other = OTHER_DAY.search(t) if kind != "time" else None
            return Action(kind, other.group(1)) if other else Action(kind)
    return None
