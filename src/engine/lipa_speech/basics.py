"""Simple things answered on this computer, at once, without the lipa agent: the time, the date, the day.

Only plain questions count ("What time is it?", "What's the date today?"), so questions for the agent like "What time do you
open?" still reach it. While music plays they need the wake word, like anything else: "Lipa, what time is it?".
"""
import re
from datetime import datetime

from .youtube.commands import WAKE, clean

TIME = re.compile(r"^(?:(?:do you know|can you tell me|tell me)\s+)?(?:what(?:'s| is)\s+the\s+time|what\s+time\s+(?:is\s+it|it\s+is)"
                  r"|the\s+time|time)(?:\s+(?:now|right now|please|here))?$")
DATE = re.compile(r"^(?:(?:do you know|can you tell me|tell me)\s+)?(?:what(?:'s| is)\s+(?:the\s+date|today's date|the date today)"
                  r"|what\s+date\s+is\s+(?:it|today)|today's\s+date|the\s+date)(?:\s+(?:today|now|please))?$")
DAY = re.compile(r"^(?:(?:do you know|can you tell me|tell me)\s+)?(?:what|which)(?:'s| is)?\s+(?:the\s+)?day"
                 r"(?:\s+(?:is\s+it|is\s+today|it\s+is|today))?(?:\s+today)?$")


def spoken_time(now: datetime) -> str:
    hour = now.hour % 12 or 12
    return f"{hour} {'AM' if now.hour < 12 else 'PM'}" if now.minute == 0 else f"{hour}:{now.minute:02d} {'AM' if now.hour < 12 else 'PM'}"


def answer(text: str, now: "datetime | None" = None) -> "str | None":
    """What to say, or None when it isn't one of these questions."""
    woke = WAKE.match(text)
    t = clean(text[woke.end():] if woke else text).replace("’", "'")
    now = now or datetime.now()
    if TIME.match(t):
        return f"It's {spoken_time(now)}."
    if DATE.match(t):
        return f"It's {now:%A}, {now:%B} {now.day}, {now.year}."
    if DAY.match(t):
        return f"It's {now:%A}."
    return None
