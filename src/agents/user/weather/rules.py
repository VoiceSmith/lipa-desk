"""Weather, Simple rules: plain weather questions, with a city or not."""
import re

from lipa_core import Action
from lipa_core.words import WAKE, clean

CITY = r"(?:\s+(?:in|for|at)\s+(?P<city>[a-z][a-z .'-]{1,40}?))?"
WHEN = r"(?:\s+(?:today|now|right now|(?P<{}>tomorrow|for tomorrow)))?"  # Named twice: before or after the city
BEFORE, AFTER = WHEN.format("before"), WHEN.format("after")
ASK = r"^(?:(?:can you tell me|tell me|do you know)\s+)?"
WHATS = r"(?:what(?:'s| is)?|whats|watch)"  # Speech to text often hears "what's the" as "watch the", "whats the" or "what the"
QUESTIONS = [
    rf"(?:{WHATS}|how(?:'s| is))\s+the\s+weather(?:\s+like)?{BEFORE}{CITY}{AFTER}",
    rf"(?:the\s+)?weather(?:\s+forecast)?(?:\s+report)?{BEFORE}{CITY}{AFTER}",
    rf"(?:is it|will it|is it going to|it is going to)\s+(?:rain|snow)(?:ing)?{BEFORE}{CITY}{AFTER}",
    rf"how\s+(?:hot|cold|warm)\s+is\s+it(?:\s+outside)?{BEFORE}{CITY}{AFTER}",
    rf"{WHATS}\s+the\s+temperature(?:\s+outside)?{BEFORE}{CITY}{AFTER}",
]
PATTERNS = [re.compile(ASK + q + r"(?:\s+please)?$") for q in QUESTIONS]
NOT_CITIES = ("your", "the cafe", "the shop", "the store", "the restaurant", "the office")

def understand(text: str) -> "Action | None":
    woke = WAKE.match(text)
    t = clean(text[woke.end():] if woke else text).replace("’", "'")
    for pattern in PATTERNS:
        m = pattern.match(t)
        if m:
            city = (m.group("city") or "").strip()
            if city.startswith(NOT_CITIES):
                return None
            return Action("tomorrow" if m.group("before") or m.group("after") else "now", city)
    return None
