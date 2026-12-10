"""Focused's Simple rules: pausing it and turning it back on, by voice."""
import re

from lipa_core import Action
from lipa_core.words import WAKE, clean

FOCUS = r"(?:the\s+)?focus(?:ed)?(?:\s+mode)?"
FOR = (r"(?:\s+for)?\s+(?:(?P<fifteen>15|fifteen)\s*(?:minutes?|mins?)|(?P<thirty>30|thirty)\s*(?:minutes?|mins?)|half\s+an\s+hour"
       r"|(?P<hour>an?|one|1)\s+hours?)")
PAUSE = re.compile(rf"^(?:please\s+)?(?:pause|stop|turn\s+off|switch\s+off)\s+{FOCUS}(?P<for>{FOR})?(?:\s+please)?$")
RESUME = re.compile(rf"^(?:please\s+)?(?:(?:resume|unpause|restart)\s+{FOCUS}|{FOCUS}\s+(?:back\s+)?on"
                    rf"|(?:turn|switch)\s+(?:on\s+{FOCUS}(?:\s+again)?|{FOCUS}\s+(?:back\s+)?on))(?:\s+please)?$")


def understand(text: str) -> "Action | None":
    woke = WAKE.match(text)
    t = clean(text[woke.end():] if woke else text).replace("’", "'")
    if m := PAUSE.match(t):
        if m["hour"]:
            return Action("pause", "60")
        if m["thirty"] or (m["for"] and "half" in m["for"]):
            return Action("pause", "30")
        return Action("pause", "15")
    if RESUME.match(t):
        return Action("resume")
    return None
