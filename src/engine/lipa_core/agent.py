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

The contract is checked when the class is defined, so a broken agent fails as the engine starts, never at someone's command:
no SKILL, a SKILL.md with a mistake, or a tool without its method (or with other arguments) is a TypeError or ValueError there.
"""
from pathlib import Path
from typing import Callable, ClassVar

from .action import Action
from . import skill
from .skill import Skills
from .web import Web

SORRY = "Sorry, I couldn't do that."
FINAL = ("handle", "do")  # The same for every agent: how a sentence becomes a checked action


class Agent:
    SKILL: ClassVar[Path]                              # Required: the agent's SKILL.md
    RULES: ClassVar["Callable[[str], Action | None]"]  # Optional: its Simple rules (a function); without them only a model understands it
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

    def __init__(self, http: "Callable | None" = None, brain: "Callable | None" = None,
                 enabled: "Callable[[], bool]" = lambda: True, network: "tuple[str, ...]" = ()):
        self.web = Web(http, self.skills.network + tuple(network))  # Only its sites (SKILL.md network), for reading and opening
        self.brain = brain or (lambda: None)  # The brain chosen in Settings; None: its own simple rules
        self.enabled = enabled                # Settings can turn an agent off: then everything goes to the lipa agent

    # Defaults every agent inherits. Override listen, failed or status; keep handle and do as they are.

    async def handle(self, text: str) -> "str | None":
        """A sentence heard -> what to say once done; None: not for this agent (it goes on to the lipa agent); "": ignore it."""
        if not self.enabled():
            return None
        text, reply = self.listen(text)
        if reply is not None:
            return reply
        brain = self.brain()
        action = await brain.understand(text) if brain else self.skills.rules(text)
        if action is None:
            return None
        try:
            return await self.do(action)
        except Exception as e:  # A site that doesn't answer, a site that isn't its own...
            print(f"lipa-speech: {self.skills.name} couldn't do {action}: {e}", flush=True)
            return self.failed(action)

    async def do(self, a: Action) -> "str | None":
        """Does one tool, only if SKILL.md allows it as given; None when it doesn't."""
        if not self.skills.allows(a):
            return None
        tool = self.skills.tools[a.kind]
        return await getattr(self, a.kind)(**{p.name: getattr(a, p.name) for p in tool.params})

    def listen(self, text: str) -> "tuple[str, str | None]":
        """Before the brain: (the text to understand, None), or (_, what to say) to answer here. Default: everything goes on."""
        return text, None

    def failed(self, action: Action) -> str:
        """What to say when a tool fails."""
        return SORRY

    def status(self) -> dict:
        """What the app's screen shows about this agent (YouTube: what is playing). Default: nothing."""
        return {}
