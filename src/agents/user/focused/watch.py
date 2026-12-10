"""What Focused decides, from the tabs it is shown: pure, so the tests check it without a browser.

Only toxic sites count (TOXIC); every other tab is ignored. On them, two rules:
  reels  each swipe is a new address, so it counts the reels: too many, and they're stopped
  time   a toxic site in front of you too long, and it's stopped
After a stop, toxic sites rest for a short break. Paused, it stops nothing.
"""
from dataclasses import dataclass
from urllib.parse import urlsplit

TOXIC = ("youtube.com", "instagram.com", "facebook.com", "linkedin.com",              # Add a site here to watch it too
         "poki.com", "crazygames.com", "miniclip.com", "roblox.com", "y8.com", "friv.com")  # Games
REELS = ("youtube.com/shorts", "instagram.com/reel", "facebook.com/reel")
ALLOWED = ("linkedin.com/jobs",)  # Pages of a toxic site that are work, not scrolling: never counted
BREAK = 5 * 60   # Seconds toxic sites rest after a stop
RESET = 2 * 60   # Seconds away from them that start the counts again
STEP = 10        # At most this many seconds counted between two looks (the computer slept)


@dataclass(frozen=True)
class Tab:
    browser: str      # "Google Chrome"
    window: int       # 1 is the front window
    index: int        # Its place in the window, from 1
    url: str
    front: bool       # The tab you are looking at: the front window's active tab, in the browser in front


def kind_of(url: str) -> "str | None":
    """ "reel", "toxic" (any other page of a toxic site) or None."""
    parts = urlsplit(url) if url.startswith(("http://", "https://")) else None
    host = (parts.hostname or "") if parts else ""
    for prefix in ("www.", "m.", "web."):
        host = host.removeprefix(prefix)
    if host not in TOXIC or f"{host}{parts.path}".lower().startswith(ALLOWED):
        return None
    return "reel" if f"{host}{parts.path}".lower().startswith(REELS) else "toxic"


class Watch:
    def __init__(self):
        self.reels: "set[str]" = set()  # The different reels seen since the count started
        self.seconds = 0.0        # Seconds a toxic site has been in front, in a row
        self.away = 0.0           # Seconds with no toxic site in front
        self.rest_until = 0.0     # Toxic sites rest until then (time.time())
        self.paused_until = 0.0
        self.stopped = 0          # Stops today
        self.day = ""
        self.last = 0.0

    def look(self, tabs: "list[Tab]", now: float, day: str, reels: "int | None", minutes: int) -> "list[tuple[Tab, str]]":
        """Every tab open now -> [(tab, why)] to replace; why is "reels", "time" or "rest". reels None: reels aren't counted
        (0: stopped at once); minutes 0: time isn't counted."""
        step = min(max(now - self.last, 0.0), STEP) if self.last else 0.0
        self.last = now
        if day != self.day:
            self.day, self.stopped = day, 0
        if now < self.paused_until:
            return []
        toxic = [t for t in tabs if kind_of(t.url)]
        if now < self.rest_until:
            return self.stop(toxic, "rest")
        front = next((t for t in toxic if t.front), None)
        self.away = 0.0 if front else self.away + step
        if self.away >= RESET:
            self.reels, self.seconds = set(), 0.0
        if reels is not None:
            self.reels |= {t.url for t in toxic if kind_of(t.url) == "reel"}
            if self.reels and len(self.reels) > reels:
                return self.stop(toxic, "reels", now)
        if front and minutes:
            self.seconds += step
            if self.seconds >= minutes * 60:
                return self.stop(toxic, "time", now)
        return []

    def stop(self, tabs: "list[Tab]", why: str, now: float = 0.0) -> "list[tuple[Tab, str]]":
        """Every toxic tab goes; a new stop (not a rest) starts the break and the counts again."""
        if why != "rest":
            self.reels, self.seconds, self.rest_until = set(), 0.0, now + BREAK
        self.stopped += why != "rest"
        return [(t, why) for t in tabs]

    def pause(self, minutes: int, now: float) -> None:
        self.paused_until = now + minutes * 60
        self.seconds = 0.0

    def resume(self) -> None:
        self.paused_until = 0.0
