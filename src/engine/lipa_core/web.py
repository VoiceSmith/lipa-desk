"""An agent's way out to the internet: only the sites its SKILL.md lists (network), for reading a page and for opening one.
Anything else is refused, so an agent can't send what was said anywhere else.

It guards what agents do through it, not what Python code could do on its own: the agents shipped here go through it, and
the tests check they do. Truly locking a third-party agent in needs it to run in its own process (later).
"""
from urllib.parse import urlsplit

import aiohttp


class Web:
    def __init__(self, session: "callable", hosts: "tuple[str, ...]"):
        self.session, self.hosts = session, frozenset(hosts)  # session: the engine's aiohttp.ClientSession, when it is up

    def allows(self, url: str) -> bool:
        u = urlsplit(url)
        return u.scheme in ("https", "http") and (u.hostname or "") in self.hosts

    def check(self, url: str) -> str:
        if not self.allows(url):
            raise PermissionError(f"{urlsplit(url).hostname or url} isn't one of this agent's sites ({', '.join(sorted(self.hosts))})")
        return url

    async def text(self, url: str, timeout: float = 5) -> str:
        async with self.session().get(self.check(url), headers={"Accept-Language": "en"},
                                      timeout=aiohttp.ClientTimeout(total=timeout)) as r:
            return await r.text()
