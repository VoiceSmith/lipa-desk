"""YouTube by voice: "open YouTube", "play lo-fi jazz", "search YouTube for pasta recipes", then "pause", "next", "louder".

YouTube opens in the browser (BrowserPlayer), where nothing can control it. In the desktop app, player mode (Settings, or
saying "player mode") plays it in the app's own window instead (AppPlayer), so it can be controlled by voice and by the
buttons on the home screen. Anything that isn't a YouTube command goes to the lipa agent ("Can you open on Sunday?" is a question).
While music plays, the microphone hears the song too: then only player commands count, and other words reach the agent only
when they start with "Lipa", so lyrics never do. Nothing said by voice ever runs as a program or a shell command.

Understanding what was said is the brain's (brain/, chosen in Settings): simple rules (these patterns), or the rules first
and the small Qwen model for phrasings they miss, like "put some jazz on". This file does what it understood.
"""
import asyncio
import json
import re
import webbrowser
from dataclasses import dataclass
from urllib.parse import quote_plus

import aiohttp

HOME = "https://www.youtube.com"
RESULTS = "https://www.youtube.com/results?search_query={}"
WATCH = "https://www.youtube.com/watch?v={}"
POLITE = re.compile(r"^(?:(?:hey|hi|ok|okay)\s+lipa\b[,!]?\s*)?(?:(?:ok|okay|alright|all right|now|so|hey)\b[,!]?\s+)?"
                    r"(?:(?:please|can you|could you|would you|will you|would you mind|"
                    r"i want to|i'd like to|i would like to|let's|lets)\s+)*", re.I)
VAGUE = re.compile(r"^(?:it|that|this|them|again|a game|games|along|with|around|music)\b")  # "play it again": no song named
VIDEO = re.compile(r'"videoId":"([\w-]{11})"')
WAKE = re.compile(r"^\W*(?:hey\s+|ok\s+|okay\s+)?lipa\b[\s,.!:]*", re.I)  # "Lipa, what time do you open?" while music plays

# Controls for what is playing, in the order they are tried. A bare "stop" only pauses while music plays (Desktop.handle):
# otherwise it may mean the call is over. A bare "close" counts only said on its own, never among lyrics ("close to you").
SHUT = r"(?:the\s+|this\s+)?(?:song|music|video|youtube|player|window)"
CLOSE = rf"(?:close|quit|exit|shut(?:\s+down)?)\s+{SHUT}|turn\s+off\s+{SHUT}"  # "Stop ..." always only pauses
MEDIA = r"(?:\s+(?:the\s+|this\s+)?(?:song|music|video|track|one|it|youtube|playback|playing))?"
CONTROLS = [
    ("close", rf"{CLOSE}|close(?:\s+it)?"),
    ("next", rf"(?:(?:play|go to|skip to)\s+)?(?:the\s+)?next{MEDIA}|skip{MEDIA}|next one"),
    ("previous", rf"(?:(?:play|go to|go back to)\s+)?(?:the\s+)?(?:previous|last|prior){MEDIA}|go back"),
    ("replay", rf"(?:play it again|replay{MEDIA}|restart{MEDIA}|start (?:it )?over|from the (?:start|beginning))"),
    ("pause", rf"pause{MEDIA}|stop (?:the\s+|this\s+)?(?:song|music|video|track|playing|playback|youtube)|hold on"),
    ("resume", rf"resume{MEDIA}|unpause{MEDIA}|continue{MEDIA}|play|keep playing"),
    ("unmute", rf"unmute{MEDIA}|sound on"),
    ("mute", rf"mute{MEDIA}|sound off|silence"),
    ("louder", rf"(?:make it\s+)?louder|(?:turn|crank)\s+(?:it|the\s+(?:music|volume|sound))\s+up|volume up|turn it up"),
    ("quieter", rf"(?:make it\s+)?(?:quieter|softer)|(?:turn)\s+(?:it|the\s+(?:music|volume|sound))\s+down|volume down|turn it down"),
]
CONTROL_WHOLE = [(name, re.compile(rf"^(?:{p})$")) for name, p in CONTROLS]
CONTROL_ANYWHERE = [(name, re.compile(rf"(?:^|[\s,.!?])(?:{CLOSE if name == 'close' else p})(?:$|[\s,.!?])"))
                    for name, p in CONTROLS if name != "resume"]
STOP = re.compile(r"^stop(?:\s+(?:it|now|please|that))*$")
SAID = {"close": "Closed YouTube.", "next": "Next one.", "previous": "Going back.", "replay": "From the start.", "pause": "Paused.", "resume": "Playing.",
        "mute": "Muted.", "unmute": "Sound on.", "louder": "Louder.", "quieter": "Quieter."}
SEARCH_ADDS = {"music": " official video song", "lyrics": " lyrics"}  # What YouTube plays (Settings): added to the search
NEEDS_APP = "I can do that in the lipa desk app, where YouTube plays inside it."
CLOSE_BROWSER = "That's playing in your browser: close its tab there. Say “player mode” and songs play in the app, where I can close them."
IN_BROWSER = "That's playing in your browser, where I can't control it. Say “player mode” and songs play in the app, with controls."


@dataclass
class Action:
    kind: str         # open | play | search | control | mode
    target: str = ""  # the song or video to play, what to search, which control (next, pause, ...), or mode (video, music, lyrics, app, browser)
    style: str = ""   # play: "" as Settings say (YouTube plays), or this once: "lyrics" ("... with lyrics"), "video" (a story, a how-to)


def clean(text: str) -> str:
    t = POLITE.sub("", text.strip().lower()).strip(" .!?,")
    return re.sub(r"\s+(?:please|for me|now)$", "", t)


def control_of(t: str, anywhere: bool = False) -> "str | None":
    for name, pattern in (CONTROL_ANYWHERE if anywhere else CONTROL_WHOLE):
        if pattern.search(t):
            return name
    return None


def understand(text: str) -> "Action | None":
    """The rules. None when it isn't clearly a YouTube command."""
    t = clean(text)
    name = control_of(t)
    if name:
        return Action("control", name)
    if re.match(r"^(?:(?:turn on|switch to|use|go to)\s+)?(?:the\s+)?lyrics(?:\s+(?:mode|only|videos?))?(?:\s+on)?$"
                r"|^(?:turn|switch)\s+(?:the\s+)?lyrics(?:\s+mode)?\s+on$|^(?:show|play)\s+(?:me\s+)?(?:the\s+)?lyrics(?:\s+only)?$", t):
        return Action("mode", "lyrics")
    if re.match(r"^(?:(?:turn on|switch to|use|go to)\s+)?(?:the\s+)?(?:music(?:\s+(?:mode|only))|video\s+songs?(?:\s+mode)?)(?:\s+on)?$"
                r"|^(?:switch to|go to)\s+music$|^just\s+(?:the\s+)?(?:music|songs?)$|^only\s+(?:the\s+)?(?:music|songs?)$", t):
        return Action("mode", "music")
    if re.match(r"^(?:(?:turn on|switch to|use|go to)\s+)?(?:the\s+)?(?:music\s+)?video(?:\s+mode)?(?:\s+on)?$"
                r"|^(?:turn|switch)\s+(?:the\s+)?lyrics(?:\s+mode)?\s+off$|^(?:turn off|no)\s+(?:the\s+)?lyrics(?:\s+mode)?$"
                r"|^(?:show|play)\s+(?:me\s+)?(?:the\s+)?(?:music\s+)?videos?$", t):
        return Action("mode", "video")
    if re.match(r"^(?:(?:turn on|switch to|use|go to)\s+)?(?:the\s+)?(?:in-?app\s+|app\s+)?player(?:\s+mode)?(?:\s+on)?$|^app mode$"
                r"|^(?:play|open)\s+(?:songs\s+|it\s+|youtube\s+|videos\s+)?(?:in|inside)\s+(?:the\s+)?app$", t):
        return Action("mode", "app")
    if re.match(r"^(?:(?:turn on|switch to|use|go to)\s+)?(?:the\s+)?(?:web\s+)?browser(?:\s+mode)?$"
                r"|^(?:play|open)\s+(?:songs\s+|it\s+|youtube\s+|videos\s+)?(?:in|on)\s+(?:the\s+|my\s+)?browser$"
                r"|^(?:turn off|no)\s+(?:the\s+)?player(?:\s+mode)?$", t):
        return Action("mode", "browser")
    if re.match(r"^(?:open|launch|start|go to|show me)\s+(?:the\s+)?youtube(?:\s+app)?$", t):
        return Action("open")
    asked = watch_for(t)
    if asked:
        return Action("play", asked, style="video")
    m = re.match(r"^(?:play|put on)\s+(.+?)(?:\s+on\s+youtube)?$", t)
    if m and not VAGUE.match(m.group(1)):
        song = m.group(1)
        lyrics = re.match(r"^(.+?)\s+(?:with\s+(?:the\s+)?lyrics|lyrics(?:\s+video)?)$", song)  # "play hello with lyrics": this once
        return Action("play", lyrics.group(1), style="lyrics") if lyrics else Action("play", song)
    m = (re.match(r"^(?:search|look up|find)\s+(?:on\s+)?youtube\s+for\s+(.+)$", t)
         or re.match(r"^(?:search|look up|find)\s+(?:for\s+)?(.+?)\s+on\s+youtube$", t)
         or re.match(r"^(?:find|show me|search for)\s+(?:some\s+)?videos?\s+(?:about|of|on|for)\s+(.+)$", t))
    if m:
        return Action("search", m.group(1))
    return None


TELL = re.compile(r"^(?:tell|read|narrate)\s+(?:me|us|my\s+(?:kids?|son|daughter|children))?\s*(?:a|an|another|some)\s+"
                  r"(.*\b(?:story|stories|tale|tales|fable|poem|rhyme|rhymes)\b.*)$")
SING = re.compile(r"^sing\s+(?:me\s+|us\s+)?(?:a\s+|an\s+|the\s+)?(.+)$")
HOW_TO = re.compile(r"^(?:show|teach)\s+(?:me|us)\s+how\s+to\s+(.+)$")
WATCH_IT = re.compile(r"^(?:watch|show me)\s+(?:a\s+|an\s+|the\s+|some\s+)?(?!videos?\s+(?:about|of|on|for)\b)(.+)$")


def watch_for(t: str) -> "str | None":
    """Things to watch or listen to that aren't songs: "tell me a kids story", "show me how to tie a tie", "watch cocomelon"."""
    m = TELL.match(t)
    if m:
        return m.group(1)
    m = SING.match(t)
    if m and m.group(1) not in ("song", "something", "it", "that"):
        return m.group(1)
    m = HOW_TO.match(t)
    if m:
        return f"how to {m.group(1)}"
    m = WATCH_IT.match(t)
    if m and not VAGUE.match(m.group(1)) and m.group(1) not in ("youtube", "the lyrics", "lyrics"):
        return m.group(1)
    return None


class BrowserPlayer:
    """The engine on its own: YouTube opens in the browser, where nothing can control it."""

    playing = False
    title = ""
    muted = False
    in_app = False

    def __init__(self, open_url=webbrowser.open):
        self.open_url = open_url

    def open(self, url: str, title: str = "") -> None:
        self.open_url(url)

    def control(self, name: str) -> bool:
        return False


class AppPlayer:
    """The desktop app's player window. Each order is a line on stdout that the app acts on (LIPA_PLAYER {...}); the app tells
    the engine when the window is closed (closed())."""

    in_app = True

    def __init__(self, emit=None):
        self.emit = emit or (lambda line: print(line, flush=True))
        self.playing, self.title, self.muted = False, "", False

    def send(self, order: dict) -> None:
        self.emit(f"LIPA_PLAYER {json.dumps(order)}")

    def open(self, url: str, title: str = "") -> None:
        self.playing, self.title = True, title
        self.send({"open": url})

    def control(self, name: str) -> bool:
        if name == "pause":
            self.playing = False
        elif name in ("resume", "next", "previous", "replay"):
            self.playing = True
        elif name in ("mute", "unmute"):
            self.muted = name == "mute"
        elif name == "close":
            self.playing, self.title, self.muted = False, "", False
        self.send({"do": name})
        return True

    def closed(self) -> None:
        self.playing, self.title, self.muted = False, "", False


class Desktop:
    def __init__(self, mode: "callable", http: "callable", brain: "callable" = None, player=None, open_url=webbrowser.open,
                 plays: "callable" = lambda: "video", set_plays: "callable" = lambda style: None,
                 in_app: "callable" = lambda: True, set_in_app: "callable" = lambda on: None):
        self.mode, self.http = mode, http  # mode: YouTube by voice, on ("rules") or "off"
        self.brain = brain or (lambda: None)  # The brain chosen in Settings (brain/); None: these rules
        self.app_player, self.browser = player, BrowserPlayer(open_url)  # app_player: only in the desktop app
        self.plays, self.set_plays = plays, set_plays  # What YouTube plays (video, music, lyrics), from Settings; "lyrics mode" changes it there
        self.in_app, self.set_in_app = in_app, set_in_app  # Player mode, the same way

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

    async def handle(self, text: str) -> "str | None":
        """Does it if it is a YouTube command and returns what to say; None: it's for the lipa agent; "" : ignore it (the song)."""
        mode = self.mode()
        if mode == "off":
            return None
        if self.music_on():  # The microphone hears the song too
            woke = WAKE.match(text)
            if woke:
                text = text[woke.end():]
            elif STOP.match(clean(text)):  # "Stop": the music, while it plays
                return SAID["pause"] if self.app_player.control("pause") else ""
            elif not understand(text):  # "play <another song>" still works; otherwise only a control, even among lyrics
                name = control_of(text.lower(), anywhere=True)  # As said: "okay close the song" keeps its "close"
                return SAID[name] if name and self.app_player.control(name) else ""
        brain = self.brain()
        action = await brain.understand(text) if brain else understand(text)
        if action is None:
            return None
        try:
            return await self.do(action)
        except Exception as e:
            print(f"lipa-speech: YouTube command failed: {e}", flush=True)
            return "Sorry, I couldn't open YouTube."

    async def do(self, a: Action) -> str:
        if a.kind == "control":
            if self.controlled.control(a.target):
                return SAID[a.target]
            if a.target == "close":
                return CLOSE_BROWSER if self.app_player else "It's playing in your browser: close its tab there."
            return IN_BROWSER if self.app_player else NEEDS_APP
        if a.kind == "mode" and a.target in ("app", "browser"):
            if not self.app_player:
                return NEEDS_APP
            on = a.target == "app"
            self.set_in_app(on)
            if on:
                return "Player mode on. Songs play here, and you can say pause, next or mute."
            if self.app_player.playing:
                self.app_player.control("pause")
            return "Songs open in your browser now."
        if a.kind == "mode":
            self.set_plays(a.target)
            song = self.player.title if self.player.playing and self.player.title not in ("", "YouTube") else ""
            if song:  # Switch what is playing to that version
                self.player.open(await self.first_video(song, a.target), song)
            return f"{a.target.capitalize()} mode on." + (" Switching this song." if song else "")
        if a.kind == "open":
            self.player.open(HOME, "YouTube")
            return "Opening YouTube."
        if a.kind == "play":
            style = a.style or self.plays()
            self.player.open(await self.first_video(a.target, style), a.target)
            return f"Playing {a.target}" + (" with lyrics." if style == "lyrics" else ".")
        self.player.open(RESULTS.format(quote_plus(a.target)), a.target)
        return f"Here's {a.target} on YouTube."

    async def first_video(self, query: str, style: str = "video") -> str:
        """The top result, so it starts playing; the results page if that can't be read. Music: the song's official video; lyrics: its
        lyrics video; video: what was asked, as it was asked."""
        results = RESULTS.format(quote_plus(query + SEARCH_ADDS.get(style, "")))
        try:
            async with self.http().get(results, headers={"Accept-Language": "en"}, timeout=aiohttp.ClientTimeout(total=5)) as r:
                m = VIDEO.search(await r.text())
            return WATCH.format(m.group(1)) if m else results
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return results
