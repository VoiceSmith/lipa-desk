"""The brain is lipa.live's own text chat (POST /api/chat/{slug}): Workers AI with the page's Context and rules, streamed."""
from typing import AsyncIterator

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


class NoAgent:
    """The app's own Tap to talk before a lipa page is set: YouTube still works; anything else gets told how to reach an agent."""

    async def reply(self, messages: "list[dict]") -> AsyncIterator[str]:
        yield "I can play things on YouTube for you."
