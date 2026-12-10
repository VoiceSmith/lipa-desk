"""An agent's SKILL.md, read: what it teaches the brain (its tools, examples and cues), what it may reach (network), and the
checks that keep a brain to it. Markdown declares and teaches; code does, and every action is checked here before it is done.

SKILL.md (agents/user/youtube/SKILL.md is the example):
  front matter  name, version (1.2.0: the agent's own, raised when it changes), title, icon, kind (system: always on, part of lipa desk; user: can be switched off), description,
                network (sites), cues (word starts that make it worth asking a model), model (tools a model may name),
                starts (on, the default, or off: a user agent switched off until you switch it on),
                questions (yes: it answers questions, like the clock's "What day is tomorrow?", so a model may be asked about
                them too; no, the default: questions are for the lipa agent, and a model is never asked about them)
  ## Prompt     what a model is told first
  ## Tools      - `play(target, style?: lyrics|video)`: what it does      (target and style, optional with ?, choices with |,
                                                                          ": text" for a long one, a dictated post)
  ## Examples   - "Play hello with lyrics" → play(hello, lyrics)          (→ none: not for this agent; (model): only a model gets it)
"""
import inspect
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .action import Action
from .words import for_business, is_question

PARAMS = ("target", "style")  # An Action's arguments, in order
MAX = 80  # Longest argument: a song, a search, not a paragraph
LONG = 400  # Longest argument declared ": text" (a post someone dictates)
KINDS = ("system", "user")
TOOL = re.compile(r"^-\s+`(\w+)\((.*?)\)`:\s*(.+)$")
PARAM = re.compile(r"^(\w+)(\?)?(?::\s*([\w|-]+))?$")
EXAMPLE = re.compile(r'^-\s+"(.+?)"\s+→\s+(none|(\w+)\((.*?)\))(\s+\(model\))?$')


@dataclass
class Param:
    name: str
    optional: bool = False
    choices: "tuple[str, ...]" = ()
    long: bool = False  # Declared "target: text": a sentence or a few, up to LONG


@dataclass
class Tool:
    name: str
    params: "list[Param]"
    what: str


@dataclass
class Example:
    said: str
    action: "Action | None"
    model_only: bool = False


@dataclass
class Skills:
    """One agent's SKILL.md, read. Simple rules use rules; a model brain asks only when cues match, tells it prompt + what was
    said, and reads its answer with parse."""
    name: str
    description: str
    title: str
    icon: str
    kind: str
    network: "tuple[str, ...]"
    cues: re.Pattern
    tools: "dict[str, Tool]"
    model: "tuple[str, ...]"
    examples: "list[Example]"
    rules: "Callable[[str], Action | None]"
    intro: str = ""
    version: str = "1.0.0"  # The agent's own version, from its SKILL.md
    starts: str = "on"      # on, or off: switched off until you switch it on (user agents only)
    questions: bool = False  # It answers questions: a model may be asked about them too (default: they are the lipa agent's)
    prompt: str = field(init=False)

    def __post_init__(self):
        self.prompt = self.model_prompt()

    def worth_asking(self, text: str) -> bool:
        """Should a model be asked about this, for this agent? Only tools it may name, a cue said, and no question for the
        business (an agent that answers questions: one that isn't about the business)."""
        if not self.model or not self.cues.search(text) or not is_question(text):
            return bool(self.model) and bool(self.cues.search(text))
        return self.questions and not for_business(text)

    def allows(self, a: "Action | None", tools: "tuple[str, ...] | None" = None) -> bool:
        """Is it one of this agent's tools (or of those given), with what that tool takes?"""
        tool = self.tools.get(a.kind) if a else None
        if not tool or (tools is not None and tool.name not in tools):
            return False
        given = {p: getattr(a, p) for p in PARAMS if getattr(a, p)}
        if set(given) - {p.name for p in tool.params}:
            return False
        for p in tool.params:
            value = given.get(p.name, "")
            if (not value and not p.optional) or (value and p.choices and value not in p.choices) or len(value) > (LONG if p.long else MAX):
                return False
        return True

    def parse(self, out: str) -> "Action | None":
        """A model's answer -> an action, only if it is one of the tools a model may name, with what that tool takes."""
        m = re.search(r"\{.*?\}", out, re.S)
        try:
            d = json.loads(m.group(0)) if m else {}
        except ValueError:
            return None
        if not isinstance(d, dict):
            return None
        tool = self.tools.get(str(d.get("tool")))
        if not tool:
            return None
        a = Action(tool.name, **{p.name: str(d.get(p.name) or "").strip().lower() for p in tool.params})
        return a if self.allows(a, self.model) else None

    def model_prompt(self) -> str:
        lines = [self.intro, "Actions:"]
        for name in self.model:
            tool = self.tools[name]
            lines.append(f"{as_json(Action(name, **{p.name: '<' + p.name + '>' for p in tool.params if not p.optional}))} {tool.what}")
        lines += [f'{{"tool":"none"}} when it is not a request for {self.name}.', "Reply with the JSON only."]
        for e in self.examples:
            if e.action is None or e.action.kind in self.model:
                lines += [f"Request: {e.said}", as_json(e.action)]
        return "\n".join(lines) + "\nRequest: "


def together(skills: "list[Skills]") -> str:
    """One prompt for several agents, so a model is asked once, not once each: their tools named agent.tool."""
    lines = ["You turn a spoken request into one action for one of these agents, as JSON.", "Actions:"]
    for s in skills:
        for name in s.model:
            tool = s.tools[name]
            lines.append(f"{as_json(Action(f'{s.name}.{name}', **{p.name: '<' + p.name + '>' for p in tool.params if not p.optional}))} "
                         f"{s.name}: {tool.what}")
    lines += ['{"tool":"none"} when it is not a request for any of them.', "Reply with the JSON only."]
    for s in skills:
        for e in s.examples:
            if e.action and e.action.kind in s.model:
                named = Action(f"{s.name}.{e.action.kind}", e.action.target, e.action.style)
                lines += [f"Request: {e.said}", as_json(named)]
    return "\n".join(lines) + "\nRequest: "


def chosen(skills: "list[Skills]", out: str) -> "tuple[str, Action] | None":
    """A model's answer to together() -> (which agent, its action), checked by that agent's Skills like any answer."""
    m = re.search(r"\{.*?\}", out, re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        return None
    name, _, tool = str(d.get("tool", "") if isinstance(d, dict) else "").partition(".")
    s = next((s for s in skills if s.name == name), None)
    a = s.parse(json.dumps({**d, "tool": tool})) if s and tool else None
    return (s.name, a) if a else None


def as_json(a: "Action | None") -> str:
    d = {"tool": a.kind if a else "none"}
    d.update({p: getattr(a, p) for p in PARAMS if a and getattr(a, p)})
    return json.dumps(d, separators=(",", ":"))


def sections(text: str) -> "tuple[dict, dict]":
    """Front matter (key: value) and the ## sections' text."""
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise ValueError("SKILL.md must start with front matter between --- lines")
    front = {k.strip(): v.strip() for k, _, v in (line.partition(":") for line in m.group(1).splitlines()) if k.strip()}
    parts, name = {}, None
    for line in text[m.end():].splitlines():
        if line.startswith("## "):
            name = line[3:].strip().lower()
            parts[name] = []
        elif name:
            parts[name].append(line)
    return front, {k: "\n".join(v).strip() for k, v in parts.items()}


def words(value: str) -> "tuple[str, ...]":
    return tuple(w.strip() for w in value.split(",") if w.strip())


def tool_of(line: str) -> Tool:
    m = TOOL.match(line)
    if not m:
        raise ValueError(f"Not a tool: {line}")
    params = []
    for i, text in enumerate(words(m.group(2))):
        p = PARAM.match(text)
        if not p or i >= len(PARAMS) or p.group(1) != PARAMS[i]:
            raise ValueError(f"{m.group(1)}: arguments are target, then style ({line})")
        kind = p.group(3) or ""
        params.append(Param(p.group(1), bool(p.group(2)), () if kind in ("", "text") else tuple(kind.split("|")), kind == "text"))
    return Tool(m.group(1), params, m.group(3).strip())


def example_of(line: str) -> Example:
    m = EXAMPLE.match(line)
    if not m:
        raise ValueError(f"Not an example: {line}")
    action = None if m.group(2) == "none" else Action(m.group(3), *words(m.group(4)))
    return Example(m.group(1), action, bool(m.group(5)))


def cues_of(cues: "tuple[str, ...]") -> re.Pattern:
    """Word starts that make a sentence worth asking a model about; none: never worth it (the agent's rules know it all)."""
    return re.compile(r"\b(?:" + "|".join(map(re.escape, cues)) + ")", re.I) if cues else re.compile(r"(?!)")


def load(path: Path, rules: "Callable[[str], Action | None]") -> Skills:
    """Reads an agent's SKILL.md. A mistake in it (a tool a model may name that isn't listed, an example no tool allows) stops
    here, with the line, never at someone's command."""
    front, parts = sections(Path(path).read_text(encoding="utf-8"))
    items = lambda name: [line for line in parts.get(name, "").splitlines() if line.startswith("- ")]
    tools = {t.name: t for t in map(tool_of, items("tools"))}
    for name in words(front.get("model", "")):
        if name not in tools:
            raise ValueError(f"{path}: model may name {name}, which isn't under ## Tools")
    kind = front.get("kind", "user")
    if kind not in KINDS:
        raise ValueError(f"{path}: kind is system or user, not {kind}")
    version = front.get("version", "")
    if not re.match(r"^\d+\.\d+\.\d+$", version):
        raise ValueError(f"{path}: version is required, like 1.0.0, not {version or 'missing'}")
    starts = front.get("starts", "on")
    questions = front.get("questions", "no")
    if questions not in ("yes", "no"):
        raise ValueError(f"{path}: questions is yes or no, not {questions}")
    if starts not in ("on", "off") or (kind == "system" and starts == "off"):
        raise ValueError(f"{path}: starts is on or off (a system agent is always on), not {starts}")
    skills = Skills(name=front["name"], description=front.get("description", ""), title=front.get("title", front["name"]),
                    icon=front.get("icon", "🧩"), kind=kind, network=words(front.get("network", "")),
                    cues=cues_of(words(front.get("cues", ""))),
                    tools=tools, model=words(front.get("model", "")), examples=[example_of(x) for x in items("examples")],
                    rules=rules, intro=parts.get("prompt", ""), version=version,
                    starts=starts, questions=questions == "yes")
    for e in skills.examples:
        if e.action and not skills.allows(e.action):
            raise ValueError(f'{path}: "{e.said}" → {as_json(e.action)} is not one of its tools as listed')
    return skills


def check(skills: Skills, agent: type) -> None:
    """Every tool in SKILL.md is a method of the agent taking just what the tool takes, so nothing it lists goes undone."""
    for tool in skills.tools.values():
        method = getattr(agent, tool.name, None)
        if not callable(method):
            raise TypeError(f"{agent.__name__} has no {tool.name}(), which its SKILL.md lists")
        params = [p for p in inspect.signature(method).parameters.values() if p.name != "self"]
        if [p.name for p in params] != [p.name for p in tool.params] or any(
                (p.default is inspect.Parameter.empty) == t.optional for p, t in zip(params, tool.params)):
            raise TypeError(f"{agent.__name__}.{tool.name}{inspect.signature(method)} doesn't match its SKILL.md: "
                            f"{tool.name}({', '.join(p.name + ('?' if p.optional else '') for p in tool.params)})")
