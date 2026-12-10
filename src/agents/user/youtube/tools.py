"""The YouTube agent. It implements the core Agent contract (lipa_core): one method for each tool its SKILL.md lists
(open, play, search, control, mode), plus its own extras (the players, player mode, what plays). Hearing, asking the brain,
checking the action and doing it are inherited; every page it reads or opens goes through its Web, only to its SKILL.md sites.

While music plays, the microphone hears the song too: then only player commands count, and other words reach the agent only
when they start with "Lipa", so lyrics never do. Nothing said by voice ever runs as a program or a shell command.
"""
import asyncio
import re
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

import aiohttp

from lipa_core import Action, Agent
from lipa_core.words import WAKE, clean

from .player import BrowserPlayer
from .rules import STOP, control_of, understand
HOME = "https://www.youtube.com"
RESULTS = "https://www.youtube.com/results?search_query={}"
WATCH = "https://www.youtube.com/watch?v={}"
VIDEO = re.compile(r'"videoId":"([\w-]{11})"')
SAID = {"close": "Closed YouTube.", "next": "Next one.", "previous": "Going back.", "replay": "From the start.", "pause": "Paused.", "resume": "Playing.",
        "mute": "Muted.", "unmute": "Sound on.", "louder": "Louder.", "quieter": "Quieter."}
SEARCH_ADDS = {"music": " official video song", "lyrics": " lyrics"}  # What YouTube plays (Settings): added to the search
NEEDS_APP = "I can do that in the lipa desk app, where YouTube plays inside it."
CLOSE_BROWSER = "That's playing in your browser: close its tab there. Say “player mode” and songs play in the app, where I can close them."
IN_BROWSER = "That's playing in your browser, where I can't control it. Say “player mode” and songs play in the app, with controls."


class YouTube(Agent):
    SKILL = Path(__file__).with_name("SKILL.md")
    RULES = understand
    SETTINGS = {"plays": ("video", "music", "lyrics"),  # What YouTube plays: anything as asked, songs' official videos, lyrics videos
                "play_in": ("app", "browser")}          # Where: the desktop app's own player (pause, next by voice), or the browser

    def __init__(self, http: "callable" = None, brain: "callable" = None, player=None, open_url=webbrowser.open,
                 enabled: "callable" = lambda: True, network: "tuple[str, ...]" = (), settings=None):
        super().__init__(http=http, brain=brain, enabled=enabled, network=network, settings=settings)  # enabled: its switch
        self.app_player, self.browser = player, BrowserPlayer(open_url)  # app_player: only in the desktop app

    @property
    def player(self):
        """Where songs open now: the app's player in player mode, else the browser."""
        return self.app_player if self.app_player and self.in_app() else self.browser

    @property
    def controlled(self):
        """What controls act on: the app's player while it has something, even after switching to the browser."""
        app = self.app_player
        return app if app and (self.in_app() or app.title) else self.browser

    def music_on(self) -> bool:
        return bool(self.app_player and self.app_player.playing)

    # Overrides of the core defaults

    @classmethod
    def start(cls, host) -> "YouTube":
        """In its own process: the app's player window when inside the desktop app (its orders go through lipa desk)."""
        from .player import AppPlayer
        return cls(http=host.http, settings=host.store, player=AppPlayer(emit=host.tell_app) if host.in_app else None)

    def listen(self, text: str) -> "tuple[str, Action | str | None]":
        """While music plays the microphone hears the song too: only player commands count, and other words only after "Lipa".
        It holds the mic then (""), so the song's words reach nobody."""
        if not self.music_on():
            return text, None
        woke = WAKE.match(text)
        if woke:
            return text[woke.end():], None
        if STOP.match(clean(text)):  # "Stop": the music, while it plays
            return text, Action("control", "pause")
        if understand(text):  # "play <another song>" still works
            return text, None
        name = control_of(text.lower(), anywhere=True)  # Otherwise only a control, even among lyrics: "okay close the song"
        return text, Action("control", name) if name else ""

    def event(self, name: str) -> None:
        if name == "player-closed" and self.app_player:
            self.app_player.closed()

    def failed(self, action: Action) -> str:
        return "Sorry, I couldn't open YouTube."

    def status(self) -> dict:
        """For its widget: shown while something plays in the app's player."""
        p = self.app_player
        return {"visible": bool(p and p.title), "in_app": bool(p and p.in_app), "playing": bool(p and p.playing),
                "title": p.title if p else "", "muted": bool(p and p.muted)}

    # Its own

    def in_app(self) -> bool:
        return self.setting("play_in") == "app"

    def show(self, url: str, title: str) -> None:
        """Opens a page where songs play now, if it is one of its sites."""
        self.player.open(self.web.check(url), title)

    # The tools, as SKILL.md lists them

    async def open(self) -> str:
        self.show(HOME, "YouTube")
        return "Opening YouTube."

    async def play(self, target: str, style: str = "") -> str:
        style = style or self.setting("plays")
        self.show(await self.first_video(target, style), target)
        return f"Playing {target}" + (" with lyrics." if style == "lyrics" else ".")

    async def search(self, target: str) -> str:
        self.show(RESULTS.format(quote_plus(target)), target)
        return f"Here's {target} on YouTube."

    async def control(self, target: str) -> str:
        if self.controlled.control(target):
            return SAID[target]
        if target == "close":
            return CLOSE_BROWSER if self.app_player else "It's playing in your browser: close its tab there."
        return IN_BROWSER if self.app_player else NEEDS_APP

    async def mode(self, target: str) -> str:
        if target in ("app", "browser"):
            if not self.app_player:
                return NEEDS_APP
            on = target == "app"
            self.set_setting("play_in", target)
            if on:
                return "Player mode on. Songs play here, and you can say pause, next or mute."
            if self.app_player.playing:
                self.app_player.control("pause")
            return "Songs open in your browser now."
        self.set_setting("plays", target)
        song = self.player.title if self.player.playing and self.player.title not in ("", "YouTube") else ""
        if song:  # Switch what is playing to that version
            self.show(await self.first_video(song, target), song)
        return f"{target.capitalize()} mode on." + (" Switching this song." if song else "")

    async def first_video(self, query: str, style: str = "video") -> str:
        """The top result, so it starts playing; the results page if that can't be read. Music: the song's official video; lyrics: its
        lyrics video; video: what was asked, as it was asked."""
        results = RESULTS.format(quote_plus(query + SEARCH_ADDS.get(style, "")))
        try:
            m = VIDEO.search(await self.web.text(results))
            return WATCH.format(m.group(1)) if m else results
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return results



SKILLS = YouTube.skills
