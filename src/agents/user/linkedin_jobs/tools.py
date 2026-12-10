"""Find jobs on LinkedIn: opens LinkedIn Jobs in the browser, searched for your role and place, Easy Apply only."""
import webbrowser
from pathlib import Path
from urllib.parse import urlencode

from lipa_core import Agent

from .rules import understand

SEARCH = "https://www.linkedin.com/jobs/search/"
POSTED = {"day": ("r86400", "past 24 hours"), "week": ("r604800", "past week"), "month": ("r2592000", "past month"), "any": ("", "")}
WHERE = {"any": "", "remote": "2", "hybrid": "3", "on-site": "1"}  # LinkedIn's workplace filter


class LinkedInJobs(Agent):
    SKILL = Path(__file__).with_name("SKILL.md")
    RULES = understand
    SETTINGS = {"role": "",                                   # Your role: free text, set in its settings page
                "location": "",                               # Where: a city or country, or empty for anywhere
                "posted": ("day", "week", "month", "any"),
                "workplace": ("any", "remote", "hybrid", "on-site")}

    def __init__(self, open_url: "callable" = webbrowser.open, **kwargs):
        super().__init__(**kwargs)
        self.open_url = open_url  # The browser; the tests give their own

    # The tools, as SKILL.md lists them

    async def jobs(self, target: str = "") -> str:
        role, place = (target or self.setting("role")).strip(), self.setting("location").strip()
        posted, posted_words = POSTED[self.setting("posted")]
        query = {"keywords": role, "location": place, "f_AL": "true",  # Always Easy Apply
                 "f_TPR": posted, "f_WT": WHERE[self.setting("workplace")], "sortBy": "DD" if posted else ""}
        self.open_url(self.web.check(f"{SEARCH}?{urlencode({k: v for k, v in query.items() if v})}"))
        what = " ".join(filter(None, [self.setting("workplace") if self.setting("workplace") != "any" else "", role, "jobs"]))
        filters = ", ".join(filter(None, ["Easy Apply", posted_words]))
        said = f"Opening LinkedIn: {what}{f' in {place}' if place else ''}{f', {filters}' if filters else ''}."
        return said if role else f"{said} Set your role in its settings for a better search."

    def failed(self, action) -> str:
        return "Sorry, I couldn't open LinkedIn."


SKILLS = LinkedInJobs.skills
