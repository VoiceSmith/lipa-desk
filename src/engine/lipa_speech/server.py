"""The lipa desk engine: serves a lipa page from this computer, unchanged, and answers its voice socket here.

  GET  /                        the app's home: Talk, Music and Focus
  GET  /lipa-speech/settings    {site, slug, voice, commands, brain, plays, play_in, ready, step, version, parts, player}
  POST /lipa-speech/settings    from the home page only: saves to ~/.lipa-speech/settings.json
  POST /lipa-speech/player      from the home page only: {"do": "pause" | "resume" | "next" | ...} for the app's player window
  POST /lipa-speech/open-lipa   from the home page only: opens lipa.live (build your own agent), or {"page": "source"}: lipa desk on GitHub
  GET  /lipa-speech/status      {"app": "lipa-speech", "version", "ready", "step"}: how lipa's dashboard finds it
  POST /lipa-speech/hear        WAV audio -> {"text"}: the ear, for your own code (from this computer only; see api.py)
  POST /lipa-speech/speak       {"text", "voice"} -> WAV audio: the mouth, for your own code
  GET  /{slug}                  the lipa page (Talk opens it)
  WS   /ws/_                    Tap to talk on the home screen: the saved page's agent (YouTube only until one is set)
  WS   /ws/{slug}               the page's voice call: Whisper -> desktop command or lipa's chat -> Kokoro (call.py)
  anything else                 passed through to the lipa site (scripts, styles, the text chat)

Run: lipa-speech   (LIPA_SITE, LIPA_SLUG, SPEECH_HOST, SPEECH_PORT, SPEECH_CACHE, SPEECH_VOICE override the saved settings)
Port: 8045, or the next free one up to 8048 when another program has it; it prints LIPA_ENGINE_PORT=... for the desktop app.
"""
import asyncio
import json
import webbrowser
from importlib import metadata, resources
import os
import re
from pathlib import Path

import aiohttp
from aiohttp import web

from .talk.chat import LipaChat, NoAgent
from .talk.call import Call
from . import api, models
from .voice.ear import make_ear
from .voice.mouth import make_mouth
from .ports import Ear, Mouth
from .settings import Settings
from .brain import make_brains

PAGE_JSON = re.compile(r'<script[^>]*id="lipa-page"[^>]*>(.*?)</script>', re.S)
try:
    VERSION = metadata.version("lipa-speech")
except metadata.PackageNotFoundError:  # Run from the source folder
    VERSION = "dev"
HTTP = web.AppKey("http", aiohttp.ClientSession)
PASS_HEADERS = ("Content-Type", "Cache-Control", "Location", "ETag", "Last-Modified")
HOME = "_"  # /ws/_ : the call from the app's home screen
NO_PAGE_HELLO = "Hi! Ask me to play something on YouTube."
OPENS = {"lipa": "https://lipa.live/?utm_source=desktop-app&utm_medium=app&utm_campaign=build-your-agent",
         "source": "https://github.com/VoiceSmith/lipa-desk"}  # What the app's links open in the browser
BUTTONS = ("previous", "pause", "resume", "next", "mute", "unmute", "close")  # The home screen's player buttons


def greeting_of(page_html: str) -> str:
    """The page's own first words, from the profile it carries; lipa's default line otherwise."""
    m = PAGE_JSON.search(page_html)
    p = ((json.loads(m.group(1)) or {}).get("profile") or {}) if m else {}
    name, assistant = p.get("name") or "the owner", p.get("assistantName") or "Lipa"
    return (p.get("greeting") or "").strip() or f"Hi, I am {assistant}, {name}'s voice agent. How can I help?"


class Loading:
    """The listening and speaking models load (downloading them the first time) after the app is up, so the home page can show it getting ready."""

    def __init__(self, ready: bool = False, cache: "Path | None" = None):
        self.ready, self.step = ready, "" if ready else "Starting"
        self.marker = cache / "models-ready" if cache else None  # Left after the first load: the models are on this computer
        self.first_time = not ready and not (self.marker and self.marker.exists())

    async def load(self, ear: Ear, mouth: Mouth) -> None:
        try:
            self.step = "Getting the ears ready"
            await asyncio.to_thread(ear.load)
            self.step = "Getting the mouth ready"
            await asyncio.to_thread(mouth.load)
            self.ready, self.step, self.first_time = True, "", False
            if self.marker:
                self.marker.touch()
            print("Ready.", flush=True)
        except Exception as e:
            self.step = f"Couldn't get ready: {e}"
            print(self.step, flush=True)


def make_app(ear: Ear, mouth: Mouth, settings: Settings, settings_path: "Path | None" = None, brain_for=None,
             loading: "Loading | None" = None, desktop: "Desktop | None" = None, brains: "dict | None" = None) -> web.Application:
    brains = brains or {}  # The brains this computer can run (brain/make_brains), by their Settings name
    greetings: dict[str, str] = {}
    loading = loading or Loading(ready=True)
    app = web.Application()

    async def session(app):
        app[HTTP] = aiohttp.ClientSession(auto_decompress=True)
        yield
        await app[HTTP].close()

    def same_page(request: web.Request) -> bool:
        """From this app's own pages, not another website open in the browser."""
        host = request.headers.get("Host", "")
        return request.headers.get("Origin") in (f"http://{host}", f"https://{host}")

    def from_lipa(request: web.Request) -> bool:
        """lipa's dashboard: the site set in Settings (any localhost origin while that site is a dev one)."""
        origin, site = request.headers.get("Origin", ""), settings.site
        return origin == site or origin.startswith(("http://localhost:", "http://127.0.0.1:")) and site.startswith("http://")

    ui_dir = os.environ.get("LIPA_UI_DIR")  # While developing the app: the page from source, so a change needs only a reload

    async def home(request: web.Request):
        page = Path(ui_dir, "index.html") if ui_dir else resources.files(__package__).joinpath("ui/index.html")
        return web.Response(text=page.read_text(), content_type="text/html", headers={"Cache-Control": "no-store"})

    talks = [0]  # How many times lipa's "Talk now" asked: the app's screen starts a call when it goes up

    def brain() -> dict:
        """Settings' Brain: simple rules, or Qwen, which downloads once when chosen and then understands instead."""
        qwen = brains.get("qwen")
        return {"chosen": settings.brain, "qwen": {**models.described("qwen", getattr(ear, "models", None)),
                                                   "possible": qwen is not None,  # Apple Silicon Macs (mlx) for now
                                                   "state": qwen.state if qwen else "off", "error": qwen.error if qwen else ""}}

    def think() -> None:
        """Gets the chosen brain ready in the background: a model downloads the first time, then loads."""
        chosen = brains.get(settings.brain)
        if chosen and chosen.state in ("off", "failed"):
            asyncio.get_running_loop().create_task(chosen.prepare())

    def parts() -> dict:
        """The engine's parts for the Settings page: ears, mouth and brain run on this computer (the brain: rules, and the
        small model when it is installed); only when lipa.live is connected does your lipa agent answer questions, online."""
        def model(part):
            name = getattr(part, "MODEL", None)
            return models.described(name, getattr(part, "models", None)) if name else None
        connected = {"name": settings.agent or f"{settings.site.replace('https://', '')}/{settings.slug}",
                     "site": settings.site} if settings.slug else None
        return {"ears": model(ear), "mouth": model(mouth),
                "brain": brain(),
                "connected": connected}

    def described() -> dict:
        return {"site": settings.site, "slug": settings.slug, "voice": settings.voice, "commands": settings.commands, "brain": settings.brain, "plays": settings.plays,
                "play_in": settings.play_in, "agent": settings.agent, "talks": talks[0],
                "start_at_login": settings.start_at_login,
                "ready": loading.ready, "step": loading.step, "first_time": loading.first_time, "version": VERSION,
                "parts": parts(),
                "player": {"in_app": False, "playing": False, "title": "", "muted": False, **(desktop.status() if desktop else {})}}

    async def get_settings(request: web.Request):
        return web.json_response(described())

    async def save_settings(request: web.Request):
        if not same_page(request):
            return web.json_response({"error": "Only this app can change its settings."}, status=403)
        try:
            changes = await request.json()
            if "brain" in changes and changes["brain"] not in brains and changes["brain"] != "rules":
                raise ValueError("Qwen runs on Macs with Apple Silicon for now.")
            settings.update(changes)
        except (ValueError, TypeError) as e:
            return web.json_response({"error": str(e)}, status=400)
        think()
        if "start_at_login" in changes:
            print(f"LIPA_AUTOSTART={settings.start_at_login}", flush=True)  # The desktop app turns it on or off
        if settings_path:
            settings.save(settings_path)
        return web.json_response(described())

    async def player_control(request: web.Request):
        """The home screen's player buttons: previous, pause, resume, next, mute, unmute."""
        if not same_page(request):
            return web.json_response({"error": "Only this app can do that."}, status=403)
        name = (await request.json()).get("do")
        if not desktop or not desktop.app_player or name not in BUTTONS or not desktop.app_player.control(name):
            return web.json_response({"error": "Nothing to control."}, status=400)
        return web.json_response(described())

    def own_computer(request: web.Request) -> bool:
        """Your scripts (no Origin) and this app's pages, not other websites open in a browser."""
        return "Origin" not in request.headers or same_page(request)

    voice_lock = asyncio.Lock()  # One at a time: the models are shared with calls

    async def api_hear(request: web.Request):
        if not own_computer(request):
            return web.json_response({"error": "Only programs on this computer can use the ear."}, status=403)
        if not loading.ready:
            return web.json_response({"error": "Still getting ready. Try again in a minute."}, status=503)
        try:
            samples = api.wav_to_samples(await request.read())
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        async with voice_lock:
            text = await asyncio.to_thread(ear.hear, samples)
        return web.json_response({"text": text})

    async def api_speak(request: web.Request):
        if not own_computer(request):
            return web.json_response({"error": "Only programs on this computer can use the mouth."}, status=403)
        if not loading.ready:
            return web.json_response({"error": "Still getting ready. Try again in a minute."}, status=503)
        try:
            body = await request.json()
            text, voice = str(body.get("text", "")).strip()[:5000], body.get("voice", settings.voice)
            if not text:
                raise ValueError("Send {\"text\": \"...\"}")
        except (ValueError, TypeError, AttributeError) as e:
            return web.json_response({"error": str(e) or "Send JSON"}, status=400)
        async with voice_lock:
            pcm, rate = await asyncio.to_thread(mouth.speak, text, voice if voice in ("female", "male") else "female")
        return web.Response(body=api.samples_to_wav(pcm, rate), content_type="audio/wav")

    def lipa_cors(request: web.Request) -> dict:
        return {"Access-Control-Allow-Origin": request.headers["Origin"], "Vary": "Origin"} if from_lipa(request) else {}

    async def status(request: web.Request):
        body = {"app": "lipa-speech", "version": VERSION, "ready": loading.ready, "step": loading.step}
        if from_lipa(request):  # lipa's dashboard also sees which page this app talks to
            body["connected"], body["talks"] = settings.slug, talks[0]  # "talks": this app can do Talk now
        return web.json_response(body, headers=lipa_cors(request))

    async def connect(request: web.Request):
        """lipa's dashboard: "Connect with lipa-desk" makes this app talk to that page ({"slug": ""} disconnects)."""
        if not from_lipa(request):
            return web.json_response({"error": "Only lipa can connect this app."}, status=403)
        try:
            body = json.loads(await request.text() or "{}")  # Sent as text/plain: a simple request, no preflight
            settings.update({"slug": str(body.get("slug", "")), "agent": str(body.get("name", ""))})
        except (ValueError, TypeError, AttributeError) as e:
            return web.json_response({"error": str(e) or "Send JSON"}, status=400, headers=lipa_cors(request))
        if settings_path:
            settings.save(settings_path)
        return web.json_response({"connected": settings.slug}, headers=lipa_cors(request))

    async def talk_now(request: web.Request):
        """lipa's dashboard: "Talk now" brings the app to the front and starts a call with the connected page."""
        if not from_lipa(request):
            return web.json_response({"error": "Only lipa can do that."}, status=403)
        if not settings.slug:
            return web.json_response({"error": "Connect lipa-desk first."}, status=409, headers=lipa_cors(request))
        talks[0] += 1
        print("LIPA_TALK", flush=True)  # The desktop app shows its window and starts the call
        return web.json_response({"ok": True}, headers=lipa_cors(request))

    async def connect_preflight(request: web.Request):
        headers = lipa_cors(request)
        if headers:
            headers.update({"Access-Control-Allow-Methods": "POST", "Access-Control-Allow-Headers": "Content-Type",
                            "Access-Control-Allow-Private-Network": "true"})
        return web.Response(status=204 if headers else 403, headers=headers)

    async def open_lipa(request: web.Request):
        if not same_page(request):
            return web.json_response({"error": "Only this app can do that."}, status=403)
        try:
            page = (await request.json()).get("page") if request.can_read_body else None
        except (ValueError, AttributeError):
            page = None
        webbrowser.open(OPENS.get(page, OPENS["lipa"]) if isinstance(page, str) else OPENS["lipa"])  # Only these, never a page the request names
        return web.json_response({"ok": True})

    async def call(request: web.Request):
        slug = request.match_info["slug"]
        if not same_page(request):
            return web.Response(status=403, text="Not from this page.")
        ws = web.WebSocketResponse(heartbeat=20)
        await ws.prepare(request)
        if not loading.ready:
            await ws.send_json({"type": "error", "code": "NOT_READY", "message": "Still getting ready. Try again in a minute."})
            await ws.close()
            return ws
        if slug == HOME:  # The app's own Tap to talk: the saved page's agent, or YouTube only while none is set
            slug = settings.slug
            if not slug:
                await Call(ws, ear, mouth, NoAgent(), NO_PAGE_HELLO, settings.voice, desktop).run()
                return ws
        site = settings.site
        if (site, slug) not in greetings:
            async with request.app[HTTP].get(f"{site}/{slug}") as r:
                greetings[site, slug] = greeting_of(await r.text())
        brain = brain_for(slug) if brain_for else LipaChat(site, slug, request.app[HTTP])
        await Call(ws, ear, mouth, brain, greetings[site, slug], settings.voice, desktop).run()
        return ws

    async def passthrough(request: web.Request):
        site = settings.site
        headers = {k: v for k, v in request.headers.items() if k in ("Content-Type", "Cookie", "Accept", "If-None-Match")}
        if request.method not in ("GET", "HEAD"):
            headers["Origin"] = site  # The lipa site takes posts from its own pages, which this is
        async with request.app[HTTP].request(request.method, f"{site}{request.rel_url}", headers=headers,
                                               data=await request.read() or None, allow_redirects=False) as r:
            out = web.StreamResponse(status=r.status, headers={k: v for k, v in r.headers.items() if k in PASS_HEADERS})
            await out.prepare(request)
            async for chunk in r.content.iter_any():  # Streamed: the text chat writes its answer as it comes
                await out.write(chunk)
            await out.write_eof()
            return out

    app.cleanup_ctx.append(session)
    app.add_routes([web.get("/", home), web.get("/lipa-speech/settings", get_settings), web.post("/lipa-speech/settings", save_settings),
                    web.post("/lipa-speech/player", player_control),
                    web.post("/lipa-speech/open-lipa", open_lipa),
                    web.post("/lipa-speech/hear", api_hear), web.post("/lipa-speech/speak", api_speak),
                    web.get("/lipa-speech/status", status), web.post("/lipa-speech/connect", connect),
                    web.options("/lipa-speech/connect", connect_preflight), web.post("/lipa-speech/talk", talk_now),
                    web.get("/ws/{slug}", call), web.route("*", "/{tail:.*}", passthrough)])
    return app


def listen_to_app(player) -> None:
    """Started by the desktop app: it tells us when its player window closes, and we stop when it goes away (its pipe to us
    closes), even if it was killed."""
    import sys
    import threading

    def watch():
        for line in sys.stdin:
            if line.strip() == "player-closed":
                player.closed()
        os._exit(0)

    threading.Thread(target=watch, daemon=True).start()


def free_port(host: str, first: int, tries: int = 4) -> "int | None":
    """The first port free from `first` on (another program may hold the usual one); None when none of them is."""
    import socket
    for port in range(first, first + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, port))
                return port
            except OSError:
                continue
    return None


def main() -> None:
    from agents import youtube  # The app's agents, wired in here: the core above knows none of them

    in_app = bool(os.environ.get("LIPA_EXIT_WITH_STDIN"))  # Started by the desktop app
    player = youtube.AppPlayer() if in_app else None
    if in_app:
        listen_to_app(player)
    cache = Path(os.environ.get("SPEECH_CACHE", Path.home() / ".lipa-speech"))
    path = cache / "settings.json"
    settings = Settings.load(path, site=os.environ.get("LIPA_SITE", ""), slug=os.environ.get("LIPA_SLUG", ""),
                             voice=os.environ.get("SPEECH_VOICE", ""))
    host, wanted = os.environ.get("SPEECH_HOST", "127.0.0.1"), int(os.environ.get("SPEECH_PORT", "8045"))
    port = free_port(host, wanted)
    if port is None:  # The desktop app shows this line to the person
        print(f"LIPA_ENGINE_ERROR=lipa desk couldn't start: ports {wanted} to {wanted + 3} are all taken by other programs. "
              "Close one of them, or restart the computer, and open lipa desk again.", flush=True)
        raise SystemExit(1)
    print(f"LIPA_ENGINE_PORT={port}", flush=True)  # The desktop app opens this one
    print(f"LIPA_AUTOSTART={settings.start_at_login}", flush=True)  # And starts with the computer, or not
    ear, mouth, loading = make_ear(cache), make_mouth(cache), Loading(cache=cache)
    holder: dict = {}

    def choose(key, value):  # Said by voice ("lyrics mode", "player mode"): kept in Settings too
        settings.update({key: value})
        settings.save(path)

    brains = make_brains(cache / "models", [youtube.SKILLS])  # Settings' Brain: simple rules, or Qwen where it runs
    desktop = youtube.YouTube(mode=lambda: settings.commands, http=lambda: holder["app"][HTTP], brain=lambda: brains.get(settings.brain, brains["rules"]),
                      player=player, plays=lambda: settings.plays, set_plays=lambda style: choose("plays", style),
                      in_app=lambda: settings.play_in == "app", set_in_app=lambda on: choose("play_in", "app" if on else "browser"))
    app = make_app(ear, mouth, settings, path, loading=loading, desktop=desktop, brains=brains)
    holder["app"] = app

    async def load_later(app):
        async def ready():
            await loading.load(ear, mouth)
            await brains.get(settings.brain, brains["rules"]).prepare()  # A model chosen before gets ready too
        task = asyncio.create_task(ready())
        yield
        task.cancel()

    app.cleanup_ctx.append(load_later)
    print(f"lipa desk on http://{host}:{port} (getting ready; the first time it downloads its speech models)", flush=True)
    web.run_app(app, host=host, port=port, print=None)


if __name__ == "__main__":
    main()
