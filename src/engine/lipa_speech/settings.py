"""What the person chose on the app's Settings page, kept in ~/.lipa-speech/settings.json."""
import json
import re
from dataclasses import asdict, dataclass, fields
from pathlib import Path

SLUG = re.compile(r"^[a-z0-9-]{1,64}$")
COMMANDS = ("off", "rules")
BRAINS = ("rules", "qwen")  # Settings' Brain: simple rules, or the small Qwen model on this computer
PLAYS = ("video", "music", "lyrics")  # What YouTube plays: anything as asked, songs as their official video, songs as lyrics videos
STARTS = ("tray", "window", "manual")  # When I log in, in the menu bar / with the window open / only when I open it
OLD_STARTS = {"on": "tray", "off": "manual"}  # Saved by 0.2.5
PLAY_IN = ("browser", "app")  # Where YouTube opens: the browser, or the desktop app's own player (controls by voice and buttons)  # YouTube by voice: none, fixed phrasings only, or with the tiny model for the rest


@dataclass
class Settings:
    site: str = "https://lipa.live"  # Where the lipa page and its chat live
    slug: str = ""                   # The lipa page to talk to (lipa.live/{slug})
    voice: str = "female"            # or "male"
    commands: str = "rules"
    brain: str = "rules"
    plays: str = "video"
    play_in: str = "browser"
    start_at_login: str = "tray"     # The desktop app starts by itself at login: quietly in the menu bar, with its window, or not
    agent: str = ""                  # The connected page's assistant name, as lipa's dashboard sent it ("" before one connects)

    def update(self, changes: dict) -> None:
        """Checks and applies changes from the Settings page; raises ValueError with words for the person."""
        site = str(changes.get("site", self.site)).strip().rstrip("/")
        slug = str(changes.get("slug", self.slug)).strip().strip("/")
        if "/" in slug:  # A pasted link works too: https://lipa.live/cafe -> the site and cafe
            link, slug = slug.rsplit("/", 1)
            site = link if "://" in link else f"https://{link}"  # lipa.live/cafe: https is meant
        slug = slug.lower()
        agent = str(changes.get("agent", self.agent if slug == self.slug else "")).strip()[:60]  # Another page: its own name
        voice, commands = changes.get("voice", self.voice), changes.get("commands", self.commands)
        brain = changes.get("brain", self.brain)
        if commands == "smart":  # Saved before the Brain setting: "understand more ways of saying it" is now the Qwen brain
            commands, brain = "rules", "qwen"
        if brain not in BRAINS:
            raise ValueError(f"Brain is one of: {', '.join(BRAINS)}")
        plays, play_in = changes.get("plays", self.plays), changes.get("play_in", self.play_in)
        start_at_login = changes.get("start_at_login", self.start_at_login)
        start_at_login = OLD_STARTS.get(start_at_login, start_at_login)
        if start_at_login not in STARTS:
            raise ValueError(f"Start is one of: {', '.join(STARTS)}")
        if plays not in PLAYS:
            raise ValueError(f"YouTube plays one of: {', '.join(PLAYS)}")
        if not re.match(r"^https?://[\w.-]+(:\d+)?$", site):
            raise ValueError("The lipa site should look like https://lipa.live")
        if slug and not SLUG.match(slug):
            raise ValueError("The page name is the part after lipa.live/: letters, numbers and dashes")
        if voice not in ("female", "male"):
            raise ValueError("Voice is female or male")
        if commands not in COMMANDS:
            raise ValueError(f"YouTube by voice is one of: {', '.join(COMMANDS)}")
        if play_in not in PLAY_IN:
            raise ValueError("YouTube opens in the browser or the app's player")
        self.site, self.slug, self.voice, self.commands, self.plays, self.play_in = site, slug, voice, commands, plays, play_in
        self.brain = brain
        self.agent = agent if slug else ""
        self.start_at_login = start_at_login

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2))

    @classmethod
    def load(cls, path: Path, **overrides) -> "Settings":
        known = {f.name for f in fields(cls)}
        try:
            raw = json.loads(path.read_text())
            if raw.get("lyrics") is True and "plays" not in raw:  # Saved before "YouTube plays" had three choices
                raw["plays"] = "lyrics"
            saved = {k: v for k, v in raw.items() if k in known}
        except (OSError, ValueError):
            saved = {}
        settings = cls(**saved)
        settings.update({k: v for k, v in overrides.items() if v})
        return settings
