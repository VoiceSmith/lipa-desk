"""A connected lipa agent: its public text chat on lipa.live (POST /api/chat/{slug}), streamed."""
import re
from typing import AsyncIterator, Callable

import aiohttp


class LipaChat:
    def __init__(self, site: str, slug: str, session: aiohttp.ClientSession):
        self.url, self.origin, self.session = f"{site}/api/chat/{slug}", site, session

    async def reply(self, messages: "list[dict]") -> AsyncIterator[str]:
        async with self.session.post(self.url, json={"messages": messages}, headers={"Origin": self.origin}) as r:
            if r.status != 200:
                error = (await r.json(content_type=None) or {}).get("error") if r.content_type == "application/json" else None
                raise RuntimeError(error or f"lipa.live's chat answered {r.status}")
            async for piece in r.content.iter_any():
                yield piece.decode("utf-8", errors="ignore")


THANKS = re.compile(r"\b(?:thanks?|thank you|thankyou|cheers|appreciate it)\b", re.I)
HELLO = re.compile(r"^\W*(?:hi|hello|hey|good (?:morning|afternoon|evening))\b", re.I)
BYE = re.compile(r"\b(?:bye|goodbye|good night|see you|that's all|that is all|nothing else)\b", re.I)


class NoAgent:
    """The app's own Tap to talk before a lipa page is set: the agents still work; this answers the rest, kindly: thanks,
    hello and bye, and otherwise what it can do. can: the titles of the agents that are on."""

    def __init__(self, can: "Callable[[], list[str]]" = lambda: []):
        self.can = can

    async def reply(self, messages: "list[dict]") -> AsyncIterator[str]:
        said = messages[-1]["text"] if messages else ""
        if BYE.search(said):
            yield "Bye! Talk soon."
        elif THANKS.search(said):
            yield "My pleasure! What else can I do for you?"
        elif HELLO.search(said):
            yield "Hi! What can I do for you?"
        else:
            can = [t[0].lower() + t[1:] for t in self.can()]
            listed = f"Here's what I can do: {'; '.join(can)}. " if can else ""
            yield f"{listed}Connect your lipa page in Settings to ask anything else."
