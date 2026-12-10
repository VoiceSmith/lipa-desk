"""How lipa desk and an agent in its own process talk: one JSON object per line, on the agent's stdin and stdout. Plain JSON,
so an agent could be written in any language that reads and writes lines.

lipa desk -> agent
  {"type": "hello", "settings": {...}, "in_app": bool, "on": bool, "home": "http://127.0.0.1:8045"}
                                                                first, once: its saved settings, where it runs, whether it
                                                                is switched on, and lipa desk's own address
  {"type": "can", "id": 1, "text": "play some jazz"}           "can you?": answer with a claim, at once, doing nothing
  {"type": "do", "id": 2, "tool": "play", "target": "jazz", "style": ""}   do it: answer with said
  {"type": "taken", "by": "youtube", "text": "..."}             another agent is doing what was just said
  {"type": "setting", "key": "plays", "value": "lyrics"}        changed in its settings page (lipa desk checked it)
  {"type": "event", "name": "player-closed"}                    something happened in the app
  {"type": "on", "on": false}                                   switched on or off in Settings › Agents
  {"type": "written", "id": 3, "text": "..."}                   the answer to its write: "" when no model brain is chosen

agent -> lipa desk
  {"type": "ready", "settings": {"plays": ["video", ...]}}      started: what its settings may be
  {"type": "claim", "id": 1, "level": "sure", "action": {"kind": "play", "target": "jazz", "style": ""}, "text": "..."}
                                                                level: sure | maybe | no | hold (lipa_core.Claim)
  {"type": "said", "id": 2, "text": "Playing jazz."}            done (text null: not one of its tools as given)
  {"type": "set", "key": "plays", "value": "lyrics"}            it changed one of its settings ("lyrics mode"): keep it
  {"type": "status", "status": {...}}                           what its widget shows, after anything it was asked
  {"type": "app", "line": "LIPA_PLAYER {...}"}                  for the desktop app; lipa desk passes on only what it allows
  {"type": "write", "id": 3, "prompt": "...", "longest": 200}   text from the brain chosen in Settings, on this computer:
                                                                answered with written

Its stdin closing means lipa desk is gone: the agent exits. Its stdout closing means the agent is gone: lipa desk carries on
without it and starts it again.
"""
import json

from .action import Action, Claim

TYPES_IN = ("hello", "can", "do", "taken", "setting", "event", "on", "written")
TYPES_OUT = ("ready", "claim", "said", "set", "status", "app", "write")


def line(message: dict) -> str:
    return json.dumps(message, separators=(",", ":"), ensure_ascii=False) + "\n"


def read(text: str) -> "dict | None":
    """One line -> a message, or None when it isn't one."""
    try:
        m = json.loads(text)
    except ValueError:
        return None
    return m if isinstance(m, dict) and isinstance(m.get("type"), str) else None


def action_of(d: "dict | None") -> "Action | None":
    if not isinstance(d, dict) or not isinstance(d.get("kind"), str):
        return None
    return Action(d["kind"], str(d.get("target") or ""), str(d.get("style") or ""))


def claim_of(m: dict) -> Claim:
    return Claim(str(m.get("level", "no")), action_of(m.get("action")), str(m.get("text") or ""))


def claim_message(id_: int, c: Claim) -> dict:
    action = {"kind": c.action.kind, "target": c.action.target, "style": c.action.style} if c.action else None
    return {"type": "claim", "id": id_, "level": c.level, "action": action, "text": c.text}
