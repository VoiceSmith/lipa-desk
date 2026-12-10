"""Find jobs on LinkedIn, Simple rules: "apply for a job", with a role or not, and a few plain ways of saying it."""
import re

from lipa_core import Action
from lipa_core.words import WAKE, clean

ROLE = r"(?:\s+(?:an?\s+)?(?P<role>[a-z][a-z0-9 .+#/&-]{1,50}?))?"
JOBS = r"(?:a\s+)?(?:new\s+)?(?:job|jobs)"
ASKS = [
    rf"(?:i\s+want\s+to\s+|i'd\s+like\s+to\s+|help\s+me\s+|let's\s+)?apply\s+(?:for|to){ROLE}\s+{JOBS}",
    rf"apply\s+(?:for|to)\s+{JOBS}",
    rf"(?:find|get|search)(?:\s+me)?(?:\s+for)?{ROLE}\s+{JOBS}(?:\s+on\s+linkedin)?",
    rf"(?:open\s+)?linkedin\s+jobs",
]
PATTERNS = [re.compile(r"^" + a + r"(?:\s+please)?$") for a in ASKS]


def understand(text: str) -> "Action | None":
    woke = WAKE.match(text)
    t = clean(text[woke.end():] if woke else text).replace("’", "'")
    for pattern in PATTERNS:
        m = pattern.match(t)
        if m:
            role = (m.groupdict().get("role") or "").strip()
            return Action("jobs", "" if role in ("a", "an", "some", "any", "me", "new") else role)
    return None
