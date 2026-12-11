"""What Focused decides, from the tabs it is shown: pure, so the tests check it without a browser.

Only addictive sites count (ADDICTIVE, plus the ones you added in its settings); every other tab is ignored. On them, two rules:
  reels  each swipe is a new address, so it counts the reels: too many, and they're stopped
  time   an addictive site in front of you too long, and it's stopped
After a stop, addictive sites rest for a short break. Paused, it stops nothing.
"""
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

ADDICTIVE = ("youtube.com", "instagram.com", "facebook.com", "linkedin.com",              # Always watched; you add more in
         "poki.com", "crazygames.com", "miniclip.com", "roblox.com", "y8.com", "friv.com")  # its settings. Games
REELS = ("youtube.com/shorts", "instagram.com/reel", "facebook.com/reel")
ALLOWED = ("linkedin.com/jobs",)  # Pages of an addictive site that are work, not scrolling: never counted
BREAK = 5 * 60   # Seconds addictive sites rest after a stop
RESET = 2 * 60   # Seconds away from them that start the counts again
STEP = 10        # At most this many seconds counted between two looks (the computer slept)


SITE = re.compile(r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+$")


def site_of(text: str) -> "str | None":
    """What someone typed -> a site to watch ("https://www.Reddit.com/r/x" -> "reddit.com"), or None if it isn't one."""
    t = text.strip().lower()
    t = re.sub(r"^[a-z]+://", "", t).split("/")[0].split("?")[0].split(":")[0]
    for prefix in ("www.", "m.", "web."):
        t = t.removeprefix(prefix)
    return t if SITE.match(t) and len(t) <= 80 else None


def sites_of(text: str) -> "tuple[str, ...]":
    """A list of sites, comma-separated -> the sites, each once; the ones that aren't sites are left out."""
    found = (site_of(part) for part in re.split(r"[,\s]+", text))
    return tuple(dict.fromkeys(s for s in found if s))


@dataclass(frozen=True)
class Tab:
    browser: str      # "Google Chrome"
    window: int       # 1 is the front window
    index: int        # Its place in the window, from 1
    url: str
    front: bool       # The tab you are looking at: the front window's active tab, in the browser in front


def kind_of(url: str, sites: "tuple[str, ...]" = ADDICTIVE) -> "str | None":
    """ "reel", "addictive" (any other page of an addictive site) or None. The site itself (with www., m. or web.), not its other
    subdomains: music.youtube.com plays on; add one to the list to watch it."""
    parts = urlsplit(url) if url.startswith(("http://", "https://")) else None
    host = (parts.hostname or "") if parts else ""
    for prefix in ("www.", "m.", "web."):
        host = host.removeprefix(prefix)
    if host not in sites or f"{host}{parts.path}".lower().startswith(ALLOWED):
        return None
    return "reel" if f"{host}{parts.path}".lower().startswith(REELS) else "addictive"


class Watch:
    def __init__(self):
        self.reels: "set[str]" = set()  # The different reels seen since the count started
        self.seconds = 0.0        # Seconds an addictive site has been in front, in a row
        self.away = 0.0           # Seconds with no addictive site in front
        self.rest_until = 0.0     # Addictive sites rest until then (time.time())
        self.paused_until = 0.0
        self.stopped = 0          # Stops today
        self.day = ""
        self.last = 0.0

    def look(self, tabs: "list[Tab]", now: float, day: str, reels: "int | None", minutes: int,
             sites: "tuple[str, ...]" = ADDICTIVE) -> "list[tuple[Tab, str]]":
        """Every tab open now -> [(tab, why)] to replace; why is "reels", "time" or "rest". reels None: reels aren't counted
        (0: stopped at once); minutes 0: time isn't counted; sites: the addictive ones."""
        step = min(max(now - self.last, 0.0), STEP) if self.last else 0.0
        self.last = now
        if day != self.day:
            self.day, self.stopped = day, 0
        if now < self.paused_until:
            return []
        addictive = [t for t in tabs if kind_of(t.url, sites)]
        if now < self.rest_until:
            return self.stop(addictive, "rest")
        front = next((t for t in addictive if t.front), None)
        self.away = 0.0 if front else self.away + step
        if self.away >= RESET:
            self.reels, self.seconds = set(), 0.0
        if reels is not None:
            self.reels |= {t.url for t in addictive if kind_of(t.url, sites) == "reel"}
            if self.reels and len(self.reels) > reels:
                return self.stop(addictive, "reels", now)
        if front and minutes:
            self.seconds += step
            if self.seconds >= minutes * 60:
                return self.stop(addictive, "time", now)
        return []

    def stop(self, tabs: "list[Tab]", why: str, now: float = 0.0) -> "list[tuple[Tab, str]]":
        """Every addictive tab goes; a new stop (not a rest) starts the break and the counts again."""
        if why != "rest":
            self.reels, self.seconds, self.rest_until = set(), 0.0, now + BREAK
        self.stopped += why != "rest"
        return [(t, why) for t in tabs]

    def pause(self, minutes: int, now: float) -> None:
        self.paused_until = now + minutes * 60
        self.seconds = 0.0

    def resume(self) -> None:
        self.paused_until = 0.0
