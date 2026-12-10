"""The contract every agent follows. An agent subclasses Agent, points SKILL at its SKILL.md, and has one method per tool that
file lists. Everything else is inherited: hearing a sentence, asking the brain, checking the action against SKILL.md, doing it,
the web limited to its sites, and what to say when something fails. An agent may add its own methods; it may override a
default only where it says so below.

    class Lamp(Agent):
        SKILL = Path(__file__).with_name("SKILL.md")   # lists: switch(target: on|off)
        RULES = understand                             # optional: its Simple rules

        async def switch(self, target: str) -> str:    # one method per tool, taking what the tool takes
            ...
            return f"Lamp {target}."

An agent may also keep watch in the background (Focused: the browser's tabs): WATCH is how often, in seconds, its watch() runs,
in its own process, only while it is switched on.

Its screen is its own too, in a ui/ folder beside its SKILL.md, all optional: widget.html (its card on the main screen, shown in Preview with
preview.json's sample states), settings.html (its settings page), icon.svg, and tab.html (a page it may open in a browser
tab, at lipa desk's own address: Focused's "Reels are off"). The app mounts them in sandboxed frames that
can't go online; they talk to it only through lipa.js (lipa_core/kit). SETTINGS declares what its settings may be.

Each agent runs in its own process (runner.py), started by lipa desk: every sentence is broadcast to every agent that is on,
each claims it or not from its own rules (claim()), and only the one chosen does it (do()). A crashed agent is restarted;
when lipa desk goes, its agents go too.

The contract is checked when the class is defined, so a broken agent fails as the engine starts, never at someone's command:
no SKILL, a SKILL.md with a mistake, or a tool without its method (or with other arguments) is a TypeError or ValueError there.
"""
from pathlib import Path
from typing import Callable, ClassVar, Protocol

from .action import Action, Claim, HOLD, MAYBE, NO, SURE
from .words import is_question
from . import skill
from .skill import Skills
from .web import Web

SORRY = "Sorry, I couldn't do that."
PAGES = ("widget.html", "settings.html", "preview.json", "icon.svg", "tab.html")  # An agent's own files the app may show, in its ui/ folder
FINAL = ("handle", "do", "claim")
TEXT_MAX = 60  # Longest text a setting may hold (a city), one line


def fits(spec: "tuple[str, ...] | str", value) -> bool:
    """A setting's value as SETTINGS allows it: one of its choices, or (a str spec) a short line of text."""
    if isinstance(spec, str):
        return isinstance(value, str) and len(value) <= TEXT_MAX and "\n" not in value and "\r" not in value
    return value in spec


def default_of(spec: "tuple[str, ...] | str") -> str:
    return spec if isinstance(spec, str) else spec[0]


def spec_of(wire) -> "tuple[str, ...] | str | None":
    """A setting's spec as an agent's ready message sends it: a list of choices, or a string (text, its default)."""
    if isinstance(wire, str) and fits(wire, wire):
        return wire
    if isinstance(wire, list) and wire and all(isinstance(c, str) for c in wire):
        return tuple(wire)
    return None


def wire_of(spec: "tuple[str, ...] | str") -> "list | str":
    return spec if isinstance(spec, str) else list(spec)  # The same for every agent: how a sentence becomes a checked action


class Agent:
    SKILL: ClassVar[Path]                              # Required: the agent's SKILL.md
    RULES: ClassVar["Callable[[str], Action | None]"]  # Optional: its Simple rules (a function); without them only a model understands it
    SETTINGS: ClassVar["dict[str, tuple[str, ...] | str]"] = {}  # Optional: each setting's choices, the first the default;
                                                       # or a str: free text, that its default (Weather's city: "")
    WATCH: ClassVar[float] = 0                         # Optional: run watch() every this many seconds while on (0: never)
    skills: ClassVar[Skills]                           # Read from SKILL when the class is defined

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.__dict__.get("SKILL") is None:
            raise TypeError(f"{cls.__name__} must set SKILL to its SKILL.md")
        for name in FINAL:
            if name in cls.__dict__:
                raise TypeError(f"{cls.__name__} may not change {name}(): every agent's actions go through it, checked")
        rules = cls.__dict__.get("RULES")
        rules = getattr(rules, "__func__", rules)  # A function, or a staticmethod holding one
        cls.skills = skill.load(cls.SKILL, rules=rules or (lambda text: None))
        skill.check(cls.skills, cls)
        for key, spec in cls.SETTINGS.items():
            if spec_of(wire_of(spec) if isinstance(spec, (tuple, str)) else None) is None:
                raise TypeError(f"{cls.__name__}.SETTINGS[{key!r}] must list its choices, the default first, or be text (a str)")

    def __init__(self, http: "Callable | None" = None, brain: "Callable | None" = None,
                 enabled: "Callable[[], bool]" = lambda: True, network: "tuple[str, ...]" = (), settings: "Store | None" = None):
        self.web = Web(http, self.skills.network + tuple(network))  # Only its sites (SKILL.md network), for reading and opening
        self.brain = brain or (lambda: None)  # The brain chosen in Settings; None: its own simple rules
        self.enabled = enabled                # Settings can turn an agent off: then everything goes to the lipa agent
        self.store = settings or Memory()     # Where its settings are kept: the app's settings file, or memory

    @classmethod
    def start(cls, host: "Host") -> "Agent":
        """Makes it in its own process, from what lipa desk gives it. Override to take more of the host (YouTube: the app's
        player window)."""
        return cls(http=host.http, settings=host.store)

    # Defaults every agent inherits. Override listen, failed, status, event, taken or watch; keep claim, handle and do as they are.

    def claim(self, text: str) -> Claim:
        """"Can you?": from its own listen() and rules only, at once, doing nothing. The engine broadcasts each sentence to every
        agent that is on and gives it to the one that is sure (or asks the model, once, about the maybes)."""
        if not self.enabled():
            return Claim(NO)
        text, got = self.listen(text)
        if got == "":
            return Claim(HOLD, text=text)
        if isinstance(got, Action):
            return Claim(SURE, got, text)
        action = self.skills.rules(text)
        if action and self.skills.allows(action):
            return Claim(SURE, action, text)
        if self.skills.model and self.skills.cues.search(text) and not is_question(text):
            return Claim(MAYBE, text=text)
        return Claim(NO, text=text)

    async def handle(self, text: str) -> "str | None":
        """All of it in one go, for an agent used on its own (tests, a script): its claim, its brain for a maybe, then do it.
        What to say once done; None: not for this agent; "": ignore it (it holds the mic)."""
        claim = self.claim(text)
        if claim.level == HOLD:
            return ""
        action = claim.action
        if claim.level == MAYBE:
            brain = self.brain()
            action = await brain.understand(claim.text, [self.skills]) if brain else None
        if action is None:
            return None
        return await self.do(action)

    async def do(self, a: Action) -> "str | None":
        """Does one tool, only if SKILL.md allows it as given; None when it doesn't. What to say once done, or failed()'s words."""
        if not self.skills.allows(a):
            return None
        tool = self.skills.tools[a.kind]
        try:
            return await getattr(self, a.kind)(**{p.name: getattr(a, p.name) for p in tool.params})
        except Exception as e:  # A site that doesn't answer, a site that isn't its own...
            print(f"lipa-speech: {self.skills.name} couldn't do {a}: {e}", flush=True)
            return self.failed(a)

    def listen(self, text: str) -> "tuple[str, Action | str | None]":
        """Before its rules, doing nothing: (the text to understand, None); (_, an Action) to claim it as that; (_, "") to hold
        the mic and have it ignored by everyone. Default: everything goes on as it was heard."""
        return text, None

    def event(self, name: str) -> None:
        """Something happened in the app it may care about (YouTube: "player-closed"). Default: nothing."""

    def watch(self) -> None:
        """Every WATCH seconds while it is switched on, in a thread of its own process (it may wait on the computer: Focused
        asks the browsers for their tabs). Its status is sent again if it changed. Default: nothing."""

    def taken(self, by: str, text: str) -> None:
        """Another agent is doing what was just said. Default: nothing."""

    def failed(self, action: Action) -> str:
        """What to say when a tool fails."""
        return SORRY

    # Settings and screen, inherited

    def setting(self, key: str) -> str:
        """One of its settings, as chosen, or its default."""
        spec = self.SETTINGS[key]
        value = self.store.get(self.skills.name, key)
        return value if fits(spec, value) else default_of(spec)

    def set_setting(self, key: str, value: str) -> None:
        if key not in self.SETTINGS:
            raise ValueError(f"{self.skills.title} has no setting {key}")
        spec = self.SETTINGS[key]
        if not fits(spec, value):
            raise ValueError(f"{key} is one line of at most {TEXT_MAX} letters" if isinstance(spec, str)
                             else f"{key} is one of: {', '.join(spec)}")
        self.store.set(self.skills.name, key, value)

    def settings(self) -> dict:
        return {key: self.setting(key) for key in self.SETTINGS}

    @classmethod
    def page(cls, name: str) -> "Path | None":
        """One of its own files (PAGES) in its ui/ folder, if it has it."""
        path = Path(cls.SKILL).with_name("ui") / name
        return path if name in PAGES and path.is_file() else None

    @classmethod
    def icon_file(cls) -> Path:
        """Its icon: ui/icon.svg, if it has one (else the emoji in SKILL.md's icon)."""
        return Path(cls.SKILL).with_name("ui") / "icon.svg"

    def status(self) -> dict:
        """What its widget shows (YouTube: what is playing). "visible": False hides the widget. Default: nothing."""
        return {}


class Host(Protocol):
    """What lipa desk gives an agent in its own process (runner.py)."""
    http: "Callable"         # its web session, used through Web, only to its sites
    store: "Store"           # its settings, kept by lipa desk
    in_app: bool             # inside the desktop app (not the engine on its own)
    home: str                # lipa desk's own address ("http://127.0.0.1:8045"), where its tab.html is

    def tell_app(self, line: str) -> None:
        """A line for the desktop app (YouTube: LIPA_PLAYER {...} for the player window). lipa desk passes on only those it allows."""

    async def write(self, prompt: str, longest: int = 200) -> str:
        """Text from the brain chosen in Settings, run on this computer, at most longest letters. "" when it is Simple rules
        (no model), or the model fails: the agent then does without."""


class Store(Protocol):
    """Where agents' settings are kept, by agent name and key."""

    def get(self, agent: str, key: str) -> "str | None": ...

    def set(self, agent: str, key: str, value: str) -> None: ...


class Memory:
    """Settings kept only while it runs: for tests, and an agent used on its own."""

    def __init__(self, values: "dict | None" = None):
        self.values = values or {}

    def get(self, agent: str, key: str) -> "str | None":
        return self.values.get(agent, {}).get(key)

    def set(self, agent: str, key: str, value: str) -> None:
        self.values.setdefault(agent, {})[key] = value
