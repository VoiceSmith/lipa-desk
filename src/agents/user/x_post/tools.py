"""Write a post on X: opens X's own new-post window (its share link) with what you said in it. You press Post."""
import webbrowser
from pathlib import Path
from urllib.parse import urlencode

from lipa_core import Agent

from .rules import understand

COMPOSE = "https://x.com/intent/post"
LONGEST = 280  # X's limit for most accounts


class XPost(Agent):
    SKILL = Path(__file__).with_name("SKILL.md")
    RULES = understand
    SETTINGS = {"ending": ""}  # Added to every post, like your hashtags: free text, set in its settings page

    def __init__(self, open_url: "callable" = webbrowser.open, **kwargs):
        super().__init__(**kwargs)
        self.open_url = open_url  # The browser; the tests give their own

    # The tools, as SKILL.md lists them

    async def write(self, target: str = "") -> str:
        text = written(target)
        ending = self.setting("ending").strip()
        if ending and text:
            text = f"{text} {ending}"
        self.open_url(self.web.check(f"{COMPOSE}?{urlencode({'text': text})}" if text else COMPOSE))
        if not text:
            return "Opening a new post on X. Type it there, or say “write a tweet saying …” next time."
        long = f" It's {len(text)} characters, over {LONGEST}: shorten it there." if len(text) > LONGEST else ""
        return f"Your post is ready on X: check it and press Post.{long}"

    def failed(self, action) -> str:
        return "Sorry, I couldn't open X."


def written(said: str) -> str:
    """What was said, as a post: a capital first letter and an end mark ("good morning everyone" -> "Good morning everyone.")."""
    text = " ".join(said.split()).strip()
    if not text:
        return ""
    text = text[0].upper() + text[1:]
    return text if text[-1] in ".!?…)\"'" or text.split()[-1].startswith(("#", "@", "http")) else f"{text}."


SKILLS = XPost.skills
