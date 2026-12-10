"""The agents, as the engine sees them: each in its own process (Remote), or in this one (Local: tests, an agent on its own).
Both answer the same questions: can you?, do it, your settings, your status. route() broadcasts a sentence to them all.

  Remote   one agent's process: started here, spoken to with lipa_core.protocol, started again if it dies. When the engine
           goes, its stdin closes and it exits (on Linux the kernel also ends it); when it dies, the engine carries on.
  route    every agent that is on is asked "can you?" at once, from its own rules. One is sure: it does it, the others are
           told. Two user agents sure: you are asked which ("Weather news or YouTube?"), and your pick is remembered for
           that sentence (Choices). One holds the mic (YouTube while music plays): only system agents that are sure still answer (their rules
           match whole plain questions, so not lyrics); nobody else hears it. Only maybes: the model is asked once,
           about all of them together. Nobody: None, for the lipa agent.
"""
import asyncio
import os
import re
import sys
import time
from pathlib import Path

from lipa_core import Action, Claim, protocol, skill
from lipa_core.action import HOLD, MAYBE, NO, SURE
from lipa_core.agent import PAGES, TEXT_MAX, default_of, fits, spec_of, wire_of

CAN_WAIT = 1.0     # Seconds an agent has to answer "can you?" before it counts as no
DO_WAIT = 30.0     # And to do it (a web page may be slow)
WRITE_LONGEST = 1000  # The most an agent may ask a write for
RESTARTS = (1, 2, 5, 10, 30, 60)  # Seconds before starting a crashed agent again, longer each time it crashes
APP_LINES = ("LIPA_PLAYER ",)  # What an agent may tell the desktop app
ANSWER_WAIT = 30  # Seconds to answer "which one?" before the question is dropped
ORDINALS = {"first": 0, "one": 0, "1": 0, "second": 1, "two": 1, "2": 1, "third": 2, "three": 2, "3": 2}
SYSTEM = ("clock",)  # The system agents lipa desk ships: always on, first in a tie. No other agent can be one


class Local:
    """An agent in this process."""

    def __init__(self, agent, on=lambda: True):
        self.agent, self.skills, self.on = agent, agent.skills, on
        self.state = "running"

    @property
    def schema(self) -> dict:
        return {k: wire_of(v) for k, v in self.agent.SETTINGS.items()}

    def page(self, name: str) -> "Path | None":
        return self.agent.page(name)

    def settings(self) -> dict:
        return self.agent.settings()

    def status(self) -> dict:
        return self.agent.status()

    async def claim(self, text: str) -> Claim:
        return self.agent.claim(text)

    async def do(self, action: Action) -> "str | None":
        return await self.agent.do(action)

    async def set_setting(self, key: str, value: str) -> None:
        self.agent.set_setting(key, value)

    def taken(self, by: str, text: str) -> None:
        self.agent.taken(by, text)

    def event(self, name: str) -> None:
        self.agent.event(name)

    def switched(self) -> None:
        pass


class Remote:
    """An agent in its own process."""

    def __init__(self, folder: Path, module: str, store, on=lambda: True, in_app: bool = False, tell_app=print, home: str = ""):
        self.folder, self.module, self.store, self.on, self.in_app, self.tell_app = folder, module, store, on, in_app, tell_app
        self.home = home  # lipa desk's own address, for its tab.html
        self.skills = skill.load(folder / "SKILL.md", rules=lambda text: None)  # What it teaches the brain; its code runs there
        self.schema: dict = {}  # Its settings' choices (or text, its default), from its ready message
        self.cached: dict = {}  # Its last status
        self.state = "starting"  # starting | running | stopped (and starting again)
        self.proc: "asyncio.subprocess.Process | None" = None
        self.waiting: dict = {}
        self.next_id, self.crashes, self.stopping = 0, 0, False
        self.ready = asyncio.Event()
        self.writer = None  # async (prompt, longest) -> str: the brain chosen in Settings (server.make_app sets it)

    def page(self, name: str) -> "Path | None":
        path = self.folder / "ui" / name
        return path if name in PAGES and path.is_file() else None

    def settings(self) -> dict:
        return {k: (v if fits(spec, v) else default_of(spec)) for k, spec in self.schema.items()
                for v in [self.store.get(self.skills.name, k)]}

    def status(self) -> dict:
        return self.cached

    # Its process

    def command(self) -> list:
        if getattr(sys, "frozen", False):  # The packaged engine runs the agent itself
            return [sys.executable, "--agent", self.module]
        return [sys.executable, "-c", "import sys; from lipa_core.runner import main; main(sys.argv[1])", self.module]

    async def start(self) -> None:
        env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}  # It finds lipa_core and agents as we do
        env.pop("LIPA_EXIT_WITH_STDIN", None)
        self.ready.clear()
        self.state = "starting"
        windows = {"creationflags": 0x08000000} if sys.platform == "win32" else {}  # CREATE_NO_WINDOW: no console pops up
        self.proc = await asyncio.create_subprocess_exec(*self.command(), stdin=asyncio.subprocess.PIPE,
                                                         stdout=asyncio.subprocess.PIPE, env=env, limit=1 << 20, **windows)
        self.was_on = self.is_on()
        self.send({"type": "hello", "settings": dict(self.store.values_of(self.skills.name)), "in_app": self.in_app,
                   "on": self.was_on, "home": self.home})
        asyncio.create_task(self.reading(self.proc))

    def send(self, message: dict) -> None:
        if self.proc and self.proc.stdin and not self.proc.stdin.is_closing():
            self.proc.stdin.write(protocol.line(message).encode())

    async def reading(self, proc) -> None:
        while line := await proc.stdout.readline():
            m = protocol.read(line.decode("utf-8", "replace"))
            if m:
                self.received(m)
        await proc.wait()
        for future in self.waiting.values():  # Whatever it was asked, it won't answer now
            if not future.done():
                future.set_result(None)
        self.waiting.clear()
        if self.stopping:
            return
        self.state = "stopped"
        wait = RESTARTS[min(self.crashes, len(RESTARTS) - 1)]
        self.crashes += 1
        print(f"lipa-speech: the {self.skills.name} agent stopped ({proc.returncode}); starting it again in {wait}s", flush=True)
        await asyncio.sleep(wait)
        if not self.stopping:
            await self.start()

    def received(self, m: dict) -> None:
        kind = m["type"]
        if kind == "ready":
            self.schema = {k: spec for k, v in (m.get("settings") or {}).items() if (spec := spec_of(v)) is not None}
            self.state = "running"
            self.ready.set()
        elif kind == "status" and isinstance(m.get("status"), dict):
            self.cached = m["status"]
        elif kind == "set" and m.get("key") in self.schema and fits(self.schema[m["key"]], m.get("value")):  # It changed its own
            self.store.set(self.skills.name, m["key"], m["value"])
        elif kind == "app" and isinstance(m.get("line"), str) and m["line"].startswith(APP_LINES) and "\n" not in m["line"]:
            self.tell_app(m["line"])
        elif kind == "write" and isinstance(m.get("prompt"), str):
            asyncio.create_task(self.writing(m))
        elif kind in ("claim", "said"):
            future = self.waiting.pop(m.get("id"), None)
            if future and not future.done():
                future.set_result(m)

    async def writing(self, m: dict) -> None:
        """Its write, answered with what the brain wrote: "" without a model brain, or if it fails."""
        longest = m.get("longest") if isinstance(m.get("longest"), int) else 200
        longest = max(1, min(longest, WRITE_LONGEST))
        try:
            text = await self.writer(m["prompt"], longest) if self.writer else ""
        except Exception as e:
            print(f"lipa-speech: couldn't write for {self.skills.name}: {e}", flush=True)
            text = ""
        self.send({"type": "written", "id": m.get("id"), "text": (text or "")[:longest].strip()})

    async def ask(self, message: dict, wait: float) -> "dict | None":
        if self.state != "running":
            return None
        self.next_id += 1
        future = asyncio.get_running_loop().create_future()
        self.waiting[self.next_id] = future
        self.send({**message, "id": self.next_id})
        try:
            return await asyncio.wait_for(future, wait)
        except asyncio.TimeoutError:
            self.waiting.pop(self.next_id, None)
            return None

    async def stop(self) -> None:
        self.stopping = True
        if self.proc and self.proc.returncode is None:
            self.proc.stdin.close()  # It exits when its stdin closes
            try:
                await asyncio.wait_for(self.proc.wait(), 2)
            except asyncio.TimeoutError:
                self.proc.kill()

    # What the engine asks

    async def claim(self, text: str) -> Claim:
        m = await self.ask({"type": "can", "text": text}, CAN_WAIT)
        return protocol.claim_of(m) if m else Claim(NO)

    async def do(self, action: Action) -> "str | None":
        m = await self.ask({"type": "do", "tool": action.kind, "target": action.target, "style": action.style}, DO_WAIT)
        if m is None:
            return f"Sorry, {self.skills.title.lower()} isn't answering right now."
        return m.get("text") if isinstance(m.get("text"), str) else None

    async def set_setting(self, key: str, value: str) -> None:
        if key not in self.schema:
            raise ValueError(f"{self.skills.title} has no setting {key}")
        if not fits(self.schema[key], value):
            raise ValueError(f"{key} is one line of at most {TEXT_MAX} letters" if isinstance(self.schema[key], str)
                             else f"{key} is one of: {', '.join(self.schema[key])}")
        self.store.set(self.skills.name, key, value)
        self.send({"type": "setting", "key": key, "value": value})

    def taken(self, by: str, text: str) -> None:
        self.send({"type": "taken", "by": by, "text": text})

    def event(self, name: str) -> None:
        self.send({"type": "event", "name": name})

    def is_on(self) -> bool:
        return self.skills.kind == "system" or bool(self.on())

    def switched(self) -> None:
        """Settings › Agents may have switched it on or off: tell it, so it keeps watch only while on."""
        if self.is_on() != getattr(self, "was_on", None):
            self.was_on = self.is_on()
            self.send({"type": "on", "on": self.was_on})


def found(folder: Path) -> "list[tuple[Path, str]]":
    """Every agent in the agents folder, system/ then user/: (its folder, its module). A system agent must be one lipa desk
    ships (SYSTEM) and say kind: system; a user agent must say kind: user. Any other is left out, with a note in the log,
    so no agent can make itself always on, and one broken agent doesn't stop the rest."""
    rows = []
    for kind in ("system", "user"):
        for p in sorted(folder.glob(f"{kind}/*/SKILL.md")):
            name = p.parent.name
            try:
                said = skill.load(p, rules=lambda t: None)
            except (ValueError, KeyError, OSError) as e:
                print(f"lipa-speech: left out the agent in {p.parent}: its SKILL.md has a mistake ({e})", flush=True)
                continue
            if said.kind != kind or said.name != name or (kind == "system") != (name in SYSTEM):
                print(f"lipa-speech: left out the agent in {p.parent}: "
                      + (f"{name} isn't one of lipa desk's system agents" if kind == "system" and name not in SYSTEM else
                         f"its SKILL.md says name {said.name}, kind {said.kind}; it must be name {name}, kind {kind}"), flush=True)
                continue
            rows.append((p.parent, f"{folder.name}.{kind}.{name}"))
    return rows


class Choices:
    """Which agent you picked when two were sure, by sentence (kept in settings), and the question waiting for an answer."""

    def __init__(self, picks: "dict | None" = None, save=lambda: None, now=time.monotonic):
        self.picks = picks if picks is not None else {}
        self.save, self.now = save, now
        self.pending = None  # (the sentence's key, [(agent, claim)], asked at)

    def ask(self, text: str, options: list) -> str:
        self.pending = (key_of(text), options, self.now())
        names = [spoken(a) for a, _ in options]
        return f"Should {', '.join(names[:-1])} or {names[-1]} do that?"

    def answer(self, text: str):
        """The question's answer -> (agent, claim), remembered; None (not an answer, or too late): the question is dropped."""
        if not self.pending:
            return None
        key, options, at = self.pending
        self.pending = None
        if self.now() - at > ANSWER_WAIT:
            return None
        words = set(key_of(text).split())
        hits = [o for o in options if words & set(o[0].skills.name.split("_"))]
        place = next((ORDINALS[w] for w in key_of(text).split() if w in ORDINALS), None)
        if len(hits) != 1 and place is not None and place < len(options):
            hits = [options[place]]
        if len(hits) != 1:
            return None
        self.picks[key] = hits[0][0].skills.name
        while len(self.picks) > 200:  # The oldest go first
            self.picks.pop(next(iter(self.picks)))
        self.save()
        return hits[0]

    def picked(self, text: str, options: list):
        name = self.picks.get(key_of(text))
        return next((o for o in options if o[0].skills.name == name), None)


def key_of(text: str) -> str:
    """A sentence, as picks remember it: lower case, words only."""
    return " ".join(re.findall(r"[a-z0-9']+", text.lower().replace("’", "'")))


def spoken(agent) -> str:
    return agent.skills.name.replace("_", " ")


def first(agents: list) -> int:
    """Who wins a tie: system agents, then the order they are in."""
    return min(range(len(agents)), key=lambda i: (agents[i].skills.kind != "system", i))


async def route(text: str, agents: list, brain=None, choices: "Choices | None" = None) -> "tuple[str | None, str]":
    """A sentence -> (what was said, by which agent); (None, "") for the lipa agent; ("", name) ignored: name holds the mic;
    (a question, "choosing"): two user agents were sure, and you are asked which."""
    live = [a for a in agents if a.skills.kind == "system" or a.on()]
    answered = choices.answer(text) if choices else None
    if answered and answered[0] in live:  # "Weather": the answer to "which one?"
        agent, claim = answered
        return await doing(agent, claim.action, claim.text, live)
    claims = await asyncio.gather(*(a.claim(text) for a in live))
    held = [a for a, c in zip(live, claims) if c.level == HOLD]
    sure = [(a, c) for a, c in zip(live, claims) if c.level == SURE and c.action]
    if held:  # The mic is held (music): only a system agent that is sure still answers ("what time is it?"), never lyrics
        sure = [(a, c) for a, c in sure if a.skills.kind == "system"]
        if not sure:
            return "", held[0].skills.name
    if sure:
        agent, claim = sure[first([a for a, _ in sure])]
        if len(sure) > 1 and agent.skills.kind != "system" and choices is not None:  # Two user agents sure: yours to pick
            agent, claim = choices.picked(text, sure) or (None, None)
            if agent is None:
                return choices.ask(text, sure), "choosing"
        action = claim.action
    else:
        maybe = [(a, c) for a, c in zip(live, claims) if c.level == MAYBE]
        picked = await brain.choose(text, [a.skills for a, _ in maybe]) if maybe and brain and hasattr(brain, "choose") else None
        if not picked:
            return None, ""
        agent, action = next(a for a, _ in maybe if a.skills.name == picked[0]), picked[1]
    return await doing(agent, action, text, live)


async def doing(agent, action: Action, text: str, live: list) -> "tuple[str | None, str]":
    """The one chosen does it; the others are told."""
    for other in live:
        if other is not agent:
            other.taken(agent.skills.name, text)
    said = await agent.do(action)
    return (said, agent.skills.name) if said is not None else (None, "")
