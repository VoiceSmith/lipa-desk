"""The default brain: simple rules, instant and always ready. Plain patterns for what can be done on this computer
(youtube/commands.py: "play lo-fi jazz", "pause", "lyrics mode"...)."""
from ..youtube.commands import Action, understand


class Rules:
    name, state, error = "Simple rules", "ready", ""

    async def prepare(self) -> bool:
        return True

    async def understand(self, text: str) -> "Action | None":
        return understand(text)
