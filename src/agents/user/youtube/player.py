"""Where YouTube plays: the browser (nothing can control it) or the desktop app's own player window (voice and the home
screen's buttons control it)."""
import json
import webbrowser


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

