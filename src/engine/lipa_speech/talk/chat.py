"""A connected lipa agent: its text chat on your lipa site, streamed, sent with this app's pairing token."""
import re
from typing import AsyncIterator

import aiohttp


class LipaChat:
    def __init__(self, site: str, slug: str, session: aiohttp.ClientSession, headers: "dict | None" = None):
        self.url, self.session, self.headers = f"{site}/api/chat/{slug}", session, headers or {}

    async def reply(self, messages: "list[dict]") -> AsyncIterator[str]:
        async with self.session.post(self.url, json={"messages": messages}, headers=self.headers) as r:
            if r.status != 200:
                error = (await r.json(content_type=None) or {}).get("error") if r.content_type == "application/json" else None
                if r.status == 403:
                    error = "lipa desk isn't paired with this page. Connect it again from your lipa dashboard › Integrations."
                raise RuntimeError(error or f"lipa.live's chat answered {r.status}")
            async for piece in r.content.iter_any():
                yield piece.decode("utf-8", errors="ignore")


THANKS = re.compile(r"\b(?:thanks?|thank you|thankyou|cheers|appreciate it)\b", re.I)
HELLO = re.compile(r"^\W*(?:hi|hello|hey|good (?:morning|afternoon|evening))\b", re.I)
BYE = re.compile(r"\b(?:bye|goodbye|good night|see you|that's all|that is all|nothing else)\b", re.I)


class NoAgent:
    """The app's own Tap to talk before a lipa page is set: the agents still work; this answers the rest, kindly: thanks,
    hello and bye, and otherwise that it isn't sure. Short, so it is always heard whole."""

    async def reply(self, messages: "list[dict]") -> AsyncIterator[str]:
        said = messages[-1]["text"] if messages else ""
        if BYE.search(said):
            yield "Bye! Talk soon."
        elif THANKS.search(said):
            yield "My pleasure! What else can I do for you?"
        elif HELLO.search(said):
            yield "Hi! What can I do for you?"
        else:
            yield "Sorry, I'm not sure what that is. What can I do for you?"
