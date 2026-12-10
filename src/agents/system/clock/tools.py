"""The clock agent's tools: the time, the date and the day, from this computer's clock."""
from datetime import datetime, timedelta
from pathlib import Path

from lipa_core import Agent

from .rules import understand


class Clock(Agent):
    SKILL = Path(__file__).with_name("SKILL.md")
    RULES = understand
    SETTINGS = {"hours": ("12", "24")}  # "3:05 PM" or "15:05"

    def __init__(self, now: "callable" = datetime.now, **kwargs):
        super().__init__(**kwargs)
        self.now = now  # The computer's clock; the tests give their own

    # The tools, as SKILL.md lists them

    async def time(self) -> str:
        return f"It's {self.spoken(self.now())}."

    async def date(self, target: str = "") -> str:
        day, said = self.on(target)
        return f"{said} {day:%A}, {day:%B} {day.day}, {day.year}."

    async def day(self, target: str = "") -> str:
        day, said = self.on(target)
        return f"{said} {day:%A}."

    # Its own

    def on(self, target: str) -> "tuple[datetime, str]":
        """The day asked about, and how to start the answer: "It's", "Tomorrow is", "Yesterday was"."""
        shift, said = {"tomorrow": (1, "Tomorrow is"), "yesterday": (-1, "Yesterday was")}.get(target, (0, "It's"))
        return self.now() + timedelta(days=shift), said

    def spoken(self, now: datetime) -> str:
        if self.setting("hours") == "24":
            return f"{now.hour}:{now.minute:02d}"
        hour, half = now.hour % 12 or 12, "AM" if now.hour < 12 else "PM"
        return f"{hour} {half}" if now.minute == 0 else f"{hour}:{now.minute:02d} {half}"


SKILLS = Clock.skills
