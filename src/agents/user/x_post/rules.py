"""Write a post on X, Simple rules: "write a tweet", with what it should say or not."""
import re

from lipa_core import Action
from lipa_core.words import WAKE, POLITE

A_POST = r"(?:a\s+)?(?:new\s+)?(?:tweet|post(?:\s+on\s+(?:x|twitter))?|x\s+post)"
SAYING = r"(?:(?:\s+saying|\s+that\s+says|\s+about|\s*:)\s+(?P<text>.+))?"
ASKS = [
    rf"(?:write|make|compose|draft|start)\s+{A_POST}{SAYING}",
    rf"(?:post\s+on\s+(?:x|twitter)|tweet){SAYING}",
    r"tweet(?:\s+something)?",
    r"open\s+(?:x|twitter)",
]
PATTERNS = [re.compile(r"^" + a + r"[\s.!?]*$", re.I | re.S) for a in ASKS]


def understand(text: str) -> "Action | None":
    """Its words are kept as said, capitals and all."""
    woke = WAKE.match(text)
    t = POLITE.sub("", (text[woke.end():] if woke else text).strip()).strip().replace("’", "'")
    for pattern in PATTERNS:
        m = pattern.match(t)
        if m:
            return Action("write", (m.groupdict().get("text") or "").strip())
    return None
