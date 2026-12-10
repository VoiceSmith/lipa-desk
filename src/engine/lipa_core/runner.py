"""Runs one agent in its own process, started by lipa desk: python -c "from lipa_core.runner import main; main()" agents.system.clock
(or the packaged engine with --agent agents.system.clock). It speaks protocol.py on stdin and stdout, and exits when lipa desk goes.

If the agent crashes, only this process ends: lipa desk carries on and starts it again.
"""
import asyncio
import importlib
import os
import sys
import threading

import aiohttp

from . import protocol
from .action import Claim, NO
from .agent import Agent, fits, wire_of

WRITE_WAIT = 25  # Seconds lipa desk has to answer a write (the model may load the first time)


class Mirror:
    """Its settings, as lipa desk keeps them: read here, and every change the agent makes sent back to be kept."""

    def __init__(self, name: str, values: dict, send):
        self.name, self.values, self.send = name, dict(values), send

    def get(self, agent: str, key: str) -> "str | None":
        return self.values.get(key)

    def set(self, agent: str, key: str, value: str) -> None:
        self.values[key] = value
        self.send({"type": "set", "key": key, "value": value})


class Host:
    """What lipa desk gives the agent (lipa_core.Host)."""

    def __init__(self, store: Mirror, in_app: bool, send, home: str = "", on: bool = True):
        self.store, self.in_app, self.session, self.home, self.on = store, in_app, None, home, on
        self.send = send
        self.http = lambda: self.session
        self.writing: dict = {}  # Its writes waiting for lipa desk's answer, by id
        self.next_id = 0

    def tell_app(self, line: str) -> None:
        self.send({"type": "app", "line": line})

    async def write(self, prompt: str, longest: int = 200) -> str:
        """Text from the brain chosen in Settings, on this computer; "" when it is Simple rules, or it takes too long."""
        self.next_id += 1
        id_, future = self.next_id, asyncio.get_running_loop().create_future()
        self.writing[id_] = future
        self.send({"type": "write", "id": id_, "prompt": prompt, "longest": longest})
        try:
            return await asyncio.wait_for(future, WRITE_WAIT)
        except asyncio.TimeoutError:
            return ""
        finally:
            self.writing.pop(id_, None)

    def written(self, m: dict) -> None:
        future = self.writing.get(m.get("id"))
        if future and not future.done():
            future.set_result(m.get("text") if isinstance(m.get("text"), str) else "")


def agent_class(module: str) -> "type[Agent]":
    """The one Agent subclass its package exports."""
    found = {v for v in vars(importlib.import_module(module)).values()
             if isinstance(v, type) and issubclass(v, Agent) and v is not Agent}
    if len(found) != 1:
        raise SystemExit(f"{module} must export exactly one Agent, not {len(found)}")
    return found.pop()


def die_with_parent() -> None:
    """Linux: the kernel ends this process when lipa desk's ends, however it ends. Elsewhere its stdin closing does it."""
    if sys.platform.startswith("linux"):
        try:
            import ctypes
            import signal
            ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
        except OSError:
            pass


def main(module: "str | None" = None) -> None:
    module = module or sys.argv[-1]
    out = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8")  # The protocol's own line to lipa desk
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())  # What the agent prints goes to the log, never into the protocol
    sys.stdout = sys.stderr
    die_with_parent()
    asyncio.run(serve(module, out))


async def serve(module: str, out) -> None:
    loop = asyncio.get_running_loop()
    inbox: asyncio.Queue = asyncio.Queue()

    def send(message: dict) -> None:
        out.write(protocol.line(message))
        out.flush()

    def reading():  # A thread: works the same on Windows, macOS and Linux
        for text in sys.stdin:
            loop.call_soon_threadsafe(inbox.put_nowait, text)
        loop.call_soon_threadsafe(inbox.put_nowait, None)  # lipa desk is gone

    threading.Thread(target=reading, daemon=True).start()
    hello = None
    while hello is None:
        text = await inbox.get()
        if text is None:
            return
        m = protocol.read(text)
        hello = m if m and m["type"] == "hello" else None
    cls = agent_class(module)
    store = Mirror(cls.skills.name, hello.get("settings") or {}, send)
    host = Host(store, bool(hello.get("in_app")), send, str(hello.get("home") or ""), hello.get("on") is not False)
    host.session = aiohttp.ClientSession(auto_decompress=True)
    agent = cls.start(host)
    agent.enabled = lambda: host.on  # Switched on or off in Settings › Agents, as lipa desk tells it
    status = lambda: send({"type": "status", "status": agent.status()})
    send({"type": "ready", "settings": {k: wire_of(v) for k, v in cls.SETTINGS.items()}})
    status()

    async def watching() -> None:
        """watch() every WATCH seconds while it is on; its status sent when it changes. A mistake in it is logged, not fatal."""
        last = agent.status()
        while True:
            await asyncio.sleep(cls.WATCH)
            if not host.on:
                continue
            try:
                await asyncio.to_thread(agent.watch)
            except Exception as e:
                print(f"lipa-speech: {cls.skills.name} couldn't watch: {e}", flush=True)
            now = agent.status()
            if now != last:
                last = now
                status()

    watcher = asyncio.create_task(watching()) if cls.WATCH > 0 else None

    async def doing(m: dict) -> None:
        action = protocol.action_of({"kind": m.get("tool"), "target": m.get("target"), "style": m.get("style")})
        said = await agent.do(action) if action else None
        send({"type": "said", "id": m.get("id"), "text": said})
        status()

    try:
        while (text := await inbox.get()) is not None:
            m = protocol.read(text)
            kind = m and m["type"]
            if kind == "can":
                try:
                    claim = agent.claim(str(m.get("text", "")))
                except Exception as e:  # Its own bug: not a claim, and it keeps running
                    print(f"lipa-speech: {cls.skills.name} couldn't claim: {e}", flush=True)
                    claim = Claim(NO)
                send(protocol.claim_message(m.get("id"), claim))
            elif kind == "do":
                asyncio.create_task(doing(m))  # A slow one (a web page) doesn't hold up the next "can you?"
            elif kind == "setting" and m.get("key") in cls.SETTINGS and fits(cls.SETTINGS[m["key"]], m.get("value")):
                store.values[m["key"]] = m["value"]  # Already kept by lipa desk: no need to send it back
                status()
            elif kind == "event":
                agent.event(str(m.get("name", "")))
                status()
            elif kind == "taken":
                agent.taken(str(m.get("by", "")), str(m.get("text", "")))
            elif kind == "on":
                host.on = m.get("on") is not False
                status()
            elif kind == "written":
                host.written(m)
    finally:
        if watcher:
            watcher.cancel()
        await host.session.close()
