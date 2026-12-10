"""The default brain: simple rules, instant and always ready. It knows no words of its own: each agent's Skills bring their
patterns (agents/user/youtube/rules.py: "play lo-fi jazz", "pause", "lyrics mode"...), tried in order."""
from lipa_core import Action, Skills


class Rules:
    name, state, error = "Simple rules", "ready", ""

    def __init__(self, skills: "list[Skills]"):
        self.skills = skills

    async def prepare(self) -> bool:
        return True

    async def choose(self, text: str, skills: "list[Skills]") -> None:
        """Maybes need a model; simple rules only know what the agents' own rules know."""
        return None

    async def understand(self, text: str, skills: "list[Skills] | None" = None) -> "Action | None":
        for skill in skills or self.skills:
            action = skill.rules(text)
            if action:
                return action
        return None
