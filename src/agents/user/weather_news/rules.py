"""Weather and news, Simple rules: plain weather questions (with a city or not) and plain asks for the news (with a
topic or not)."""
import re

from lipa_core import Action
from lipa_core.words import WAKE, clean

# Weather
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

# News
TOPICS = {"tech": "technology", "technology": "technology", "business": "business", "science": "science",
          "sport": "sport", "sports": "sport", "world": "world", "india": "india", "indian": "india", "uk": "uk",
          "british": "uk", "us": "us", "american": "us", "top": "top"}
TOPIC = r"(?P<topic>" + "|".join(sorted(TOPICS, key=len, reverse=True)) + r")"
NEWS = rf"(?:(?:the\s+)?(?:latest\s+)?(?:{TOPIC}\s+)?(?:news|headlines)(?:\s+(?:from|in|for)\s+{TOPIC.replace('topic', 'place')})?)"
ASKS = [
    rf"(?:(?:what(?:'s| is| are)?|whats)\s+)?(?:today's\s+)?{NEWS}(?:\s+today)?",
    rf"(?:read|tell|give)(?:\s+me)?\s+(?:today's\s+)?{NEWS}(?:\s+today)?",
    rf"(?:any|what's)\s+new(?:s)?\s+today",
]
NEWS_PATTERNS = [re.compile(r"^(?:please\s+)?" + a + r"(?:\s+please)?$") for a in ASKS]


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
    for pattern in NEWS_PATTERNS:
        m = pattern.match(t)
        if m:
            found = m.groupdict()
            return Action("headlines", TOPICS.get(found.get("place") or found.get("topic") or "", ""))
    return None
