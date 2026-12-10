"""Write a post on X: opens X's own new-post window (its share link) with a short story about what you said. You press Post."""
import re
import webbrowser
from pathlib import Path
from urllib.parse import urlencode

from lipa_core import Agent

from .rules import understand

COMPOSE = "https://x.com/intent/post"
LONGEST = 280  # X's limit for most accounts
STORY = 200    # About how long the story is, in letters
PROMPT = ("Write one tweet of about {n} characters: a short, warm story about this, in the first person. "
          "No hashtags, no emojis, no quotes. Only the tweet.\n\n{said}")


async def nothing(prompt: str, longest: int = 200) -> str:
    return ""


class XPost(Agent):
    SKILL = Path(__file__).with_name("SKILL.md")
    RULES = understand
    SETTINGS = {"writes": ("story", "said"),  # A short story about what you said (the brain writes it), or your words as said
                "ending": ""}                 # Added to every post, like your hashtags: free text, set in its settings page

    def __init__(self, open_url: "callable" = webbrowser.open, write: "callable" = nothing, **kwargs):
        super().__init__(**kwargs)
        self.open_url = open_url  # The browser; the tests give their own
        self.write = write        # The brain chosen in Settings (lipa_core.Host.write): "" with Simple rules

    @classmethod
    def start(cls, host) -> "XPost":
        return cls(http=host.http, settings=host.store, write=host.write)

    # The tools, as SKILL.md lists them

    async def tweet(self, target: str = "") -> str:
        said = written(target)
        story = tidy(await self.write(PROMPT.format(n=STORY, said=said), STORY + 40)) if said and self.setting("writes") == "story" else ""
        text = story or said
        ending = self.setting("ending").strip()
        if ending and text:
            text = f"{text} {ending}"
        self.open_url(self.web.check(f"{COMPOSE}?{urlencode({'text': text})}" if text else COMPOSE))
        if not text:
            return "Opening a new post on X. Type it there, or say “write a tweet saying …” next time."
        long = f" It's {len(text)} characters, over {LONGEST}: shorten it there." if len(text) > LONGEST else ""
        wrote = "I wrote a short story for your post on X" if story else "Your post is ready on X"
        return f"{wrote}: check it and press Post.{long}"

    def failed(self, action) -> str:
        return "Sorry, I couldn't open X."


def written(said: str) -> str:
    """What was said, as a post: a capital first letter and an end mark ("good morning everyone" -> "Good morning everyone.")."""
    text = " ".join(said.split()).strip()
    if not text:
        return ""
    text = text[0].upper() + text[1:]
    return text if text[-1] in ".!?…)\"'" or text.split()[-1].startswith(("#", "@", "http")) else f"{text}."


def tidy(story: str) -> str:
    """The brain's story without the hashtags and emojis small models add anyway (yours come from the ending setting)."""
    story = re.sub(r"[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F\u200D]", "", story)  # Emojis
    story = re.sub(r"(?:\s*#\w+)+\s*$", "", story)                       # A run of hashtags at the end goes
    story = re.sub(r"#(\w+)", r"\1", story)                                # One inside a sentence stays, as a word
    return written(re.sub(r"\s+([.,!?])", r"\1", story))


SKILLS = XPost.skills
