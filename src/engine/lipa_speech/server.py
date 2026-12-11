"""The lipa desk engine: serves a lipa page from this computer, unchanged, and answers its voice socket here.

  GET  /                        the app's home: Talk, Focus and Settings
  GET  /lipa-speech/settings    {site, slug, voice, brain, off, agents, in_app, ready, step, version, parts}
  POST /lipa-speech/settings    from the home page only: saves to ~/.lipa-speech/settings.json
  GET  /lipa-speech/agents/{name}/{file}   an agent's own widget.html, settings.html (lipa.js, lipa.css written in; sandboxed,
                                           offline), preview.json or icon.svg
  POST /lipa-speech/agents/{name}/do       from the home page only: {tool, target, style}, one of its tools, checked like voice
  POST /lipa-speech/agents/{name}/settings from the home page only: {key, value}, one of its settings, checked by the agent
  GET  /lipa-speech/kit/{lipa.js|lipa.css} what agents' pages use to talk to the app and look like it (lipa_core/kit)
  POST /lipa-speech/open-lipa   from the home page only: opens lipa.live (build your own agent), or {"page": "source"}: lipa desk on GitHub
  GET  /lipa-speech/status      {"app": "lipa-speech", "version", "ready", "step"}: how lipa's dashboard finds it
  POST /lipa-speech/hear        WAV audio -> {"text"}: the ear, for your own code (from this computer only; see api.py)
  POST /lipa-speech/speak       {"text", "voice"} -> WAV audio: the mouth, for your own code
  GET  /{slug}                  the lipa page (Talk opens it)
  WS   /ws/_                    Tap to talk on the home screen: the saved page's agent (YouTube only until one is set)
  WS   /ws/{slug}               the page's voice call: Whisper -> an agent here (YouTube, Clock) or lipa's chat -> Kokoro (call.py)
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
import sys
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
from .pairing import Pairing
import lipa_core
from lipa_core import Action
from . import crew
from .brain import make_brains, runner_of, runners

KIT = Path(lipa_core.__file__).resolve().parent / "kit"  # lipa.js and lipa.css, for agents' pages
KIT_TAGS = {"lipa.css": '<link rel="stylesheet" href="/lipa-speech/kit/lipa.css">',  # How a page asks for them; served written in
            "lipa.js": '<script src="/lipa-speech/kit/lipa.js"></script>'}


class Saved:
    """Agents' settings, kept in the settings file: a lipa_core.Store. "Lyrics mode" said by voice is kept too."""

    def __init__(self, settings: Settings, path: Path):
        self.settings, self.path = settings, path

    def get(self, agent: str, key: str) -> "str | None":
        return self.settings.get(agent, key)

    def set(self, agent: str, key: str, value: str) -> None:
        self.settings.set(agent, key, value)
        self.settings.save(self.path)

    def values_of(self, agent: str) -> dict:
        return self.settings.values_of(agent)


PAGE_JSON = re.compile(r'<script[^>]*id="lipa-page"[^>]*>(.*?)</script>', re.S)
try:
    VERSION = metadata.version("lipa-speech")
except metadata.PackageNotFoundError:  # Run from the source folder
    VERSION = "dev"
HTTP = web.AppKey("http", aiohttp.ClientSession)
PAIR_WAIT = 60  # Seconds you have to answer "Pair with ...?" in the app
PASS_HEADERS = ("Content-Type", "Cache-Control", "Location", "ETag", "Last-Modified")
HOME = "_"  # /ws/_ : the call from the app's home screen
NO_PAGE_HELLO = "Hi! What can I do for you?"
OPENS = {"lipa": "https://lipa.live/?utm_source=desktop-app&utm_medium=app&utm_campaign=build-your-agent",
         "source": "https://github.com/lipalive/lipa-desk"}  # What the app's links open in the browser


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
            self.step = "Learning to listen"
            await asyncio.to_thread(ear.load)
            self.step = "Finding its voice"
            await asyncio.to_thread(mouth.load)
            self.ready, self.step, self.first_time = True, "", False
            if self.marker:
                self.marker.touch()
            print("Ready.", flush=True)
        except Exception as e:
            self.step = f"Couldn't get ready: {e}"
            print(self.step, flush=True)


def make_app(ear: Ear, mouth: Mouth, settings: Settings, settings_path: "Path | None" = None, brain_for=None,
             loading: "Loading | None" = None, brains: "dict | None" = None,
             agents: "list | None" = None, in_app: bool = False, remake=None, pairing: "Pairing | None" = None,
             confirm=None) -> web.Application:
    pairing = pairing or Pairing()  # This app's token for the connected page (pairing.py)
    # Asks you before pairing: async (name, page) -> True to allow. In the desktop app, its own Allow / Deny window, answered
    # over its private pipe, which no other program can write to. On its own (scripts, tests): allowed.
    confirm = confirm or (lambda name, page: asyncio.sleep(0, True))
    brains = brains or {}  # The brains this computer can run (brain/make_brains), by their Settings name
    # Every agent in src/agents: in its own process (crew.Remote), or a lipa_core.Agent here (tests, run on its own)
    agents = [a if isinstance(a, (crew.Remote, crew.Local)) else
              crew.Local(a, on=lambda a=a: a.skills.name not in settings.off) for a in agents or []]
    system = {a.skills.name for a in agents if a.skills.kind == "system"}

    async def write(prompt: str, longest: int) -> str:
        """An agent's write (lipa_core.Host.write): the brain chosen in Settings, if it has a model; "" with Simple rules."""
        brain = brains.get(settings.brain)
        return await brain.write(prompt, longest) if brain is not None and hasattr(brain, "write") else ""

    for a in agents:
        if isinstance(a, crew.Remote):
            a.writer = write
    choices = crew.Choices(settings.picks, save=lambda: settings.save(settings_path) if settings_path else None)
    greetings: dict[str, str] = {}
    loading = loading or Loading(ready=True)
    async def no_framing(request: web.Request, response: web.StreamResponse):
        """Only agents' pages may be shown in a frame. An agent's page is sandboxed by its own header (agent_file); this keeps
        it from navigating itself to the app's home, or a lipa page, and acting as the app from inside the frame."""
        if not request.path.startswith("/lipa-speech/agents/"):
            response.headers.setdefault("X-Frame-Options", "DENY")

    app = web.Application()
    app.on_response_prepare.append(no_framing)  # Before any response is sent, streamed lipa pages too

    async def session(app):
        app[HTTP] = aiohttp.ClientSession(auto_decompress=True)
        remote = [a for a in agents if isinstance(a, crew.Remote)]
        for a in remote:
            await a.start()
        yield
        for a in remote:
            await a.stop()
        await app[HTTP].close()

    def same_page(request: web.Request) -> bool:
        """From this app's own pages, not another website open in the browser."""
        host = request.headers.get("Host", "")
        return request.headers.get("Origin") in (f"http://{host}", f"https://{host}")

    def on_this_computer(request: web.Request) -> bool:
        """Asked for by this computer's own address (127.0.0.1 or localhost), not a web name made to point here."""
        host = request.headers.get("Host", "").rsplit(":", 1)[0] if not request.headers.get("Host", "").startswith("[") \
            else request.headers["Host"].split("]")[0] + "]"
        return host in ("127.0.0.1", "localhost", "[::1]")

    def from_lipa(request: web.Request) -> bool:
        """lipa's dashboard: the site set in Settings (any localhost origin while that site is a dev one), asking this
        computer's own address."""
        origin, site = request.headers.get("Origin", ""), settings.site
        return on_this_computer(request) and (origin == site or origin.startswith(("http://localhost:", "http://127.0.0.1:"))
                                               and site.startswith("http://"))

    ui_dir = os.environ.get("LIPA_UI_DIR")  # While developing the app: the page from source, so a change needs only a reload

    async def home(request: web.Request):
        page = Path(ui_dir, "index.html") if ui_dir else resources.files(__package__).joinpath("ui/index.html")
        return web.Response(text=page.read_text(), content_type="text/html", headers={"Cache-Control": "no-store"})

    talks = [0]  # How many times lipa's "Talk now" asked: the app's screen starts a call when it goes up

    def brain() -> dict:
        """Settings' Brain: simple rules, or Qwen, which downloads once when chosen and then understands instead."""
        own, use = brains.get("own"), runner_of(settings.runner)
        small = lambda key: {**models.described(key, getattr(ear, "models", None), use or "mlx"),
                             "possible": key in brains,  # Apple Silicon Macs (mlx) for now
                             "state": brains[key].state if key in brains else "off", "error": brains[key].error if key in brains else ""}
        return {"chosen": settings.brain, "runner": settings.runner, "using": use, "runners": runners(),
                "own": {"model": settings.own_model, "name": own.name if own else "", "state": own.state if own else "off",
                        "error": own.error if own else ""},
                "qwen": small("qwen"), "gemma": small("gemma")}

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

    def listed() -> list:
        """Settings › Agents: system agents first, then user agents, each with its switch."""
        rows = [{"name": a.skills.name, "version": a.skills.version, "title": a.skills.title, "icon": a.skills.icon, "kind": a.skills.kind,
                 "description": a.skills.description, "on": a.skills.kind == "system" or a.skills.name not in settings.off,
                 **({"icon_url": f"/lipa-speech/agents/{a.skills.name}/icon.svg"} if a.page("icon.svg") else {}),
                 "widget": bool(a.page("widget.html")), "settings_page": bool(a.page("settings.html")),
                 "settings": a.settings(), "status": a.status(), "state": a.state}
                for a in agents]
        return sorted(rows, key=lambda r: (r["kind"] != "system", r["title"].lower()))

    def agent_named(request: web.Request):
        agent = next((a for a in agents if a.skills.name == request.match_info["name"]), None)
        if not agent:
            raise web.HTTPNotFound()
        return agent

    async def agent_file(request: web.Request):
        """One of an agent's own files (lipa_core PAGES), from its folder: no other file can be asked for. Its pages may run
        their own script and styles, but load nothing, go online, or be anything but a sandboxed frame."""
        path = agent_named(request).page(request.match_info["file"])
        if not path:
            raise web.HTTPNotFound()
        kinds = {".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml"}
        headers = {"Content-Type": kinds[path.suffix], "Cache-Control": "no-cache"}
        if path.suffix != ".html":
            return web.FileResponse(path, headers=headers)
        # Its page gets lipa.js and lipa.css written into it, so it needs no other file: it loads nothing, from anywhere
        page = path.read_text(encoding="utf-8")
        page = page.replace(KIT_TAGS["lipa.css"], f"<style>{(KIT / 'lipa.css').read_text(encoding='utf-8')}</style>")
        page = page.replace(KIT_TAGS["lipa.js"], f"<script>{(KIT / 'lipa.js').read_text(encoding='utf-8')}</script>")
        home = f"http://{request.headers.get('Host', '')}"  # Not 'self': a sandboxed page has no origin of its own to match
        headers["Content-Security-Policy"] = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
                                              "font-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'; "
                                              f"frame-ancestors {home}; sandbox allow-scripts")
        return web.Response(text=page, headers=headers)

    async def kit(request: web.Request):
        kinds = {"lipa.js": "text/javascript; charset=utf-8", "lipa.css": "text/css; charset=utf-8"}
        name = request.match_info["file"]
        if name not in kinds:
            raise web.HTTPNotFound()
        return web.FileResponse(KIT / name, headers={"Content-Type": kinds[name], "Cache-Control": "no-cache"})

    async def routed(text: str) -> "tuple[str | None, str]":
        """A sentence heard in a call, broadcast to the agents (crew.route); the brain chosen in Settings settles the maybes."""
        return await crew.route(text, agents, brains.get(settings.brain, brains.get("rules")), choices)

    async def agent_do(request: web.Request):
        """A button in an agent's widget: one of its tools, through the same checks as a voice command."""
        if not same_page(request):
            return web.json_response({"error": "Only this app can do that."}, status=403)
        agent = agent_named(request)
        if agent.skills.kind != "system" and agent.skills.name in settings.off:
            return web.json_response({"error": f"{agent.skills.title} is off."}, status=400)
        body = await request.json()
        action = Action(str(body.get("tool", "")), str(body.get("target", "")), str(body.get("style", "")))
        said = await agent.do(action)  # Checked against its SKILL.md; a failure comes back as what to say
        if said is None:
            return web.json_response({"error": "That isn't one of its tools."}, status=400)
        return web.json_response({"said": said, **described()})

    async def agent_setting(request: web.Request):
        """Its settings page: one of its settings, checked by the agent, then saved."""
        if not same_page(request):
            return web.json_response({"error": "Only this app can change its settings."}, status=403)
        agent = agent_named(request)
        body = await request.json()
        try:
            await agent.set_setting(str(body.get("key", "")), str(body.get("value", "")))
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        if settings_path:
            settings.save(settings_path)
        return web.json_response(described())

    def described() -> dict:
        return {"site": settings.site, "slug": settings.slug, "voice": settings.voice, "brain": settings.brain, "off": settings.off, "agents": listed(),
                "in_app": in_app, "agent": settings.agent, "talks": talks[0],
                "start_at_login": settings.start_at_login, "listen": settings.listen,
                "wake_word": settings.wake_word,
                "ready": loading.ready, "step": loading.step, "first_time": loading.first_time, "version": VERSION,
                "parts": parts()}

    async def get_settings(request: web.Request):
        return web.json_response(described())

    async def save_settings(request: web.Request):
        if not same_page(request):
            return web.json_response({"error": "Only this app can change its settings."}, status=403)
        try:
            changes = await request.json()
            if changes.get("brain") in ("qwen", "gemma", "own") and "qwen" not in brains:
                raise ValueError("Models can't run on this computer: llama.cpp is missing.")
            had, page = (settings.own_model, settings.runner), (settings.site, settings.slug)
            if isinstance(changes.get("off"), list) and system & set(changes["off"]):
                raise ValueError("System agents are part of lipa desk and stay on.")
            settings.update(changes)
        except (ValueError, TypeError) as e:
            return web.json_response({"error": str(e)}, status=400)
        if (settings.site, settings.slug) != page:  # Disconnected (or another page): its token goes
            await pairing.unpair(request.app[HTTP], page[0])
        if (settings.own_model, settings.runner) != had and remake:  # Another model, or MLX/GGUF: new brains, ready when used
            for key in [k for k in brains if k != "rules"]:
                brains.pop(key)
            brains.update(remake(settings.own_model, settings.runner))
        think()
        for a in agents:  # Switched on or off: each is told, so it keeps watch only while on
            a.switched()
        if "start_at_login" in changes:
            print(f"LIPA_AUTOSTART={settings.start_at_login}", flush=True)  # The desktop app turns it on or off
        if settings_path:
            settings.save(settings_path)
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
        body = {"app": "lipa-speech", "version": VERSION, "ready": loading.ready, "step": loading.step, "pairs": True}
        if from_lipa(request):  # lipa's dashboard also sees which page this app talks to
            body["connected"], body["talks"] = settings.slug, talks[0]  # "talks": this app can do Talk now
        return web.json_response(body, headers=lipa_cors(request))

    async def connect(request: web.Request):
        """lipa's dashboard: "Connect with lipa-desk" pairs this app with that page, with a one-time code it swaps for this
        app's token ({"slug": ""} disconnects, and forgets the token)."""
        if not from_lipa(request):
            return web.json_response({"error": "Only lipa can connect this app."}, status=403)
        try:
            body = json.loads(await request.text() or "{}")  # Sent as text/plain: a simple request, no preflight
            slug, code = str(body.get("slug", "")).strip().lower(), str(body.get("code", ""))
            if slug:
                if not code:
                    raise ValueError("Update your lipa page to connect: it needs to send a code.")
                name = " ".join(str(body.get("name", "")).split())[:60]
                page = f"{settings.site.split('://', 1)[-1]}/{slug}"
                if not await confirm(name, page):
                    return web.json_response({"error": "Not paired: it was declined in lipa desk."}, status=403,
                                             headers=lipa_cors(request))
                await pairing.unpair(request.app[HTTP], settings.site)  # Whatever it was paired with before
                await pairing.pair(request.app[HTTP], settings.site, code, slug)
            else:
                await pairing.unpair(request.app[HTTP], settings.site)
            settings.update({"slug": slug, "agent": str(body.get("name", ""))})
        except (ValueError, TypeError, AttributeError, aiohttp.ClientError) as e:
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

    listening = [0]  # Calls listening for the wake word right now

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
        wake = settings.wake_word if slug == HOME and request.query.get("wake") == "1" else ""  # Listening for "Lipa" (Settings › Listen): only those sentences
        if wake:
            listening[0] += 1
            if listening[0] == 1:
                print("LIPA_LISTENING=on", flush=True)  # The desktop app shows it in the menu bar, with a way to stop
        try:
            if slug == HOME:  # The app's own Tap to talk: the saved page's agent, or YouTube only while none is set
                slug = settings.slug
                if not slug:
                    await Call(ws, ear, mouth, NoAgent(), NO_PAGE_HELLO, settings.voice, routed, wake).run()
                    return ws
            await page_call(ws, request, slug, wake)
        finally:
            if wake:
                listening[0] -= 1
                if not listening[0]:
                    print("LIPA_LISTENING=off", flush=True)
        return ws

    async def page_call(ws, request, slug: str, wake: bool) -> None:
        site = settings.site
        if (site, slug) not in greetings:
            async with request.app[HTTP].get(f"{site}/{slug}") as r:
                greetings[site, slug] = greeting_of(await r.text())
        brain = brain_for(slug) if brain_for else LipaChat(site, slug, request.app[HTTP], pairing.headers())
        await Call(ws, ear, mouth, brain, greetings[site, slug], settings.voice, routed, wake).run()

    async def passthrough(request: web.Request):
        site = settings.site
        headers = {k: v for k, v in request.headers.items() if k in ("Content-Type", "Cookie", "Accept", "If-None-Match")}
        if request.method not in ("GET", "HEAD"):
            headers.update(pairing.headers())  # The page's chat, as this paired app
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
                    web.post("/lipa-speech/open-lipa", open_lipa), web.get("/lipa-speech/agents/{name}/{file}", agent_file),
                    web.post("/lipa-speech/agents/{name}/do", agent_do), web.post("/lipa-speech/agents/{name}/settings", agent_setting),
                    web.get("/lipa-speech/kit/{file}", kit),
                    web.post("/lipa-speech/hear", api_hear), web.post("/lipa-speech/speak", api_speak),
                    web.get("/lipa-speech/status", status), web.post("/lipa-speech/connect", connect),
                    web.options("/lipa-speech/connect", connect_preflight), web.post("/lipa-speech/talk", talk_now),
                    web.get("/ws/{slug}", call), web.route("*", "/{tail:.*}", passthrough)])
    return app


def listen_to_app(tell, answer=lambda id_, allowed: None) -> None:
    """Started by the desktop app: it tells us when its player window closes, and your answer to "Pair with ...?"
    (pair-allow 3 / pair-deny 3); we stop when it goes away (its pipe to us closes), even if it was killed. Our agents'
    stdin closes with us, so they stop too."""
    import threading

    def watch():
        for line in sys.stdin:
            words = line.split()
            if words == ["player-closed"]:
                tell("player-closed")
            elif len(words) == 2 and words[0] in ("pair-allow", "pair-deny") and words[1].isdigit():
                answer(int(words[1]), words[0] == "pair-allow")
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
    import agents as found_agents  # The app's agents folder: the core above knows none of them; each runs in its own process

    if "--agent" in sys.argv:  # The packaged engine, started again to run one agent (crew.Remote)
        from lipa_core.runner import main as run_agent
        return run_agent(sys.argv[sys.argv.index("--agent") + 1])
    if "--password-store" in sys.argv:  # The build checks the packed engine finds this computer's password store
        from .pairing import password_store
        store = password_store()
        print(f"password store: {store.get_keyring() if store else 'none'}", flush=True)
        raise SystemExit(0 if store else 1)

    in_app = bool(os.environ.get("LIPA_EXIT_WITH_STDIN"))  # Started by the desktop app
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
    store = Saved(settings, path)
    agents = [crew.Remote(folder, module, store, on=lambda name=folder.name: name not in settings.off, in_app=in_app,
                          tell_app=lambda line: print(line, flush=True), home=f"http://{host}:{port}")
              for folder, module in crew.found(Path(found_agents.__file__).parent)]
    if settings.meet([(a.skills.name, a.skills.starts) for a in agents]):  # New agents: off if their SKILL.md says starts: off
        settings.save(path)

    def tell(name):  # The app's player window closing, told to every agent (from the thread reading the app's pipe)
        loop = holder.get("loop")
        if loop:
            loop.call_soon_threadsafe(lambda: [a.event(name) for a in agents])

    asking: dict = {}  # "Pair with ...?" questions waiting for your answer in the app, by id
    ids = iter(range(1, 1 << 30))

    def answer(id_: int, allowed: bool):  # From the thread reading the app's pipe
        loop = holder.get("loop")
        future = asking.get(id_)
        if loop and future:
            loop.call_soon_threadsafe(lambda: future.done() or future.set_result(allowed))

    async def confirm(name: str, page: str) -> bool:
        """The app's own Allow / Deny window; no answer within PAIR_WAIT seconds is no."""
        id_ = next(ids)
        asking[id_] = asyncio.get_running_loop().create_future()
        print("LIPA_PAIR " + json.dumps({"id": id_, "name": name, "page": page}), flush=True)
        try:
            return await asyncio.wait_for(asking[id_], PAIR_WAIT)
        except asyncio.TimeoutError:
            return False
        finally:
            asking.pop(id_, None)

    if in_app:
        listen_to_app(tell, answer)
    skills = [a.skills for a in agents]
    brains = make_brains(cache / "models", skills, settings.own_model, settings.runner)  # Settings' Brain, as this computer runs it
    remake = lambda own, runner: {k: v for k, v in make_brains(cache / "models", skills, own, runner).items() if k != "rules"}
    app = make_app(ear, mouth, settings, path, loading=loading, agents=agents, brains=brains, in_app=in_app, remake=remake,
                   pairing=Pairing(cache / "lipa-token"), confirm=confirm if in_app else None)
    holder["app"] = app

    async def load_later(app):
        holder["loop"] = asyncio.get_running_loop()

        async def ready():
            await loading.load(ear, mouth)  # Not the brain's model: it loads the first time it's needed (or when chosen)
        task = asyncio.create_task(ready())
        yield
        task.cancel()

    app.cleanup_ctx.append(load_later)
    print(f"lipa desk on http://{host}:{port} (getting ready; the first time it downloads its speech models)", flush=True)
    web.run_app(app, host=host, port=port, print=None)


if __name__ == "__main__":
    main()
