"""The default brain: simple rules, instant and always ready. It knows no words of its own: each agent's Skills bring their
patterns (agents/youtube/rules.py: "play lo-fi jazz", "pause", "lyrics mode"...), tried in order."""
from lipa_core import Action, Skills


class Rules:
    name, state, error = "Simple rules", "ready", ""

    def __init__(self, skills: "list[Skills]"):
        self.skills = skills

    async def prepare(self) -> bool:
        return True

    async def understand(self, text: str) -> "Action | None":
        for skill in self.skills:
            action = skill.rules(text)
            if action:
                return action
        return None
