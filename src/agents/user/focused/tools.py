"""Focused: keeps watch on the browser's tabs (watch.py decides, browsers.py reads and replaces), and pauses by voice."""
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

from lipa_core import Agent

from . import browsers
from .rules import understand
from .watch import Watch

ELSEWHERE = "Focused works on Mac for now. Windows and Linux are coming."


class Focused(Agent):
    SKILL = Path(__file__).with_name("SKILL.md")
    RULES = understand
    SETTINGS = {"reels": ("10", "0", "5", "20", "allow"),  # How many reels before they stop (0: at once), or allow them
                "minutes": ("10", "5", "15", "30", "off")}  # Minutes on a toxic site before it stops, or off
    WATCH = 2.0

    def __init__(self, home: str = "", computer=None, now=time.time, **kwargs):
        super().__init__(**kwargs)
        self.home = home                  # lipa desk's address, where the calm page is
        self.computer = computer if computer is not None else browsers.here()
        self.now = now
        self.watcher = Watch()

    @classmethod
    def start(cls, host) -> "Focused":
        return cls(home=host.home, http=host.http, settings=host.store)

    # The tools, as SKILL.md lists them

    async def pause(self, target: str) -> str:
        self.watcher.pause(int(target), self.now())
        return f"Focused is paused for {target} minutes, until {spoken(datetime.fromtimestamp(self.watcher.paused_until))}."

    async def resume(self) -> str:
        self.watcher.resume()
        return "Focused is back on."

    # Keeping watch

    def limits(self) -> "tuple[int | None, int]":
        reels, minutes = self.setting("reels"), self.setting("minutes")
        return (None if reels == "allow" else int(reels)), (0 if minutes == "off" else int(minutes))

    def watch(self) -> None:
        if self.computer is None:
            return
        now, (reels, minutes) = self.now(), self.limits()
        for tab, why in self.watcher.look(self.computer.tabs(), now, datetime.fromtimestamp(now).date().isoformat(), reels, minutes):
            query = {"why": why, "reels": reels or 0, "minutes": minutes, "until": int(self.watcher.rest_until * 1000)}
            self.computer.replace(tab, f"{self.home}/lipa-speech/agents/focused/tab.html?{urlencode(query)}")

    def status(self) -> dict:
        now, w, (reels, minutes) = self.now(), self.watcher, self.limits()
        on = self.enabled()
        problem = "" if not on else ELSEWHERE if self.computer is None else " ".join(self.computer.problems.values())
        paused = w.paused_until if on and now < w.paused_until else 0
        resting = w.rest_until if on and now < w.rest_until else 0
        seen, spent = (len(w.reels), int(w.seconds // 60)) if on else (0, 0)
        return {"off": not on, "visible": bool(paused or resting or seen or spent or problem),
                "paused_until": int(paused * 1000), "rest_until": int(resting * 1000), "reels_seen": seen,
                "reels_limit": reels or 0, "minutes_spent": spent, "minutes_limit": minutes, "stopped_today": w.stopped,
                "problem": problem}


def spoken(t: datetime) -> str:
    hour, half = t.hour % 12 or 12, "AM" if t.hour < 12 else "PM"
    return f"{hour}:{t.minute:02d} {half}"


SKILLS = Focused.skills
