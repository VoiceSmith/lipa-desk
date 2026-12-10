"""Pairing with your lipa page, like Bluetooth: the page's dashboard gives this app a one-time code, which it swaps once for
its own token. The token is sent with every chat to that page; disconnecting forgets it here and there.

Where the token is kept: your computer's own password store (macOS Keychain, Windows Credential Manager, or the Secret
Service on Linux). Where there is none (some Linux desktops), a file only you can read. It is never shown in Settings or
sent anywhere but your lipa site."""
import os
from pathlib import Path

import aiohttp

SERVICE = "lipa desk"  # How the token is named in the password store (its account: this app's folder, so copies don't mix)


def password_store():
    """The computer's password store, or None when it has none that works (then the file is used)."""
    try:
        import keyring
        from keyring.backends import fail
        store = keyring.get_keyring()
        return None if isinstance(store, fail.Keyring) or getattr(store, "priority", 1) <= 0 else keyring
    except Exception:  # Not installed, or no store on this computer
        return None


class Pairing:
    def __init__(self, path: "Path | None" = None, store=password_store):
        """path: the file used without a password store; None (tests): kept in memory only, no store either."""
        self.path, self.store = path, (store() if path else None)
        self.account = str(path.parent) if path else ""
        self.token = self.read()

    def read(self) -> str:
        if self.store:
            try:
                token = self.store.get_password(SERVICE, self.account)
                if token:
                    return token
            except Exception:
                pass
        return self.path.read_text().strip() if self.path and self.path.is_file() else ""

    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def keep(self, token: str) -> None:
        self.token = token
        if not self.path:
            return
        if self.store:
            try:
                self.store.set_password(SERVICE, self.account, token)
                self.path.unlink(missing_ok=True)  # In the store now: no copy in a file
                return
            except Exception:
                pass
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # Only you (Windows: your user folder's own rights)
        with os.fdopen(fd, "w") as f:
            f.write(token)

    def forget(self) -> None:
        self.token = ""
        if self.store:
            try:
                self.store.delete_password(SERVICE, self.account)
            except Exception:  # Nothing kept there
                pass
        if self.path:
            self.path.unlink(missing_ok=True)

    async def pair(self, session: aiohttp.ClientSession, site: str, code: str, slug: str) -> None:
        """The dashboard's one-time code -> this app's token for that page. ValueError: refused (its reason)."""
        async with session.post(f"{site}/api/desk/connect", json={"code": code}) as r:
            body = await r.json(content_type=None) if r.content_type == "application/json" else {}
            if r.status != 200 or not isinstance(body, dict) or not isinstance(body.get("token"), str):
                raise ValueError((body or {}).get("error") or f"Your lipa site answered {r.status}")
            if body.get("slug") != slug:
                raise ValueError("That code is for another page.")
            self.keep(body["token"])

    async def unpair(self, session: aiohttp.ClientSession, site: str) -> None:
        """Forgets the token here, and tells your lipa site (if it can be reached: it can disconnect it there too)."""
        token = self.token
        self.forget()
        if not token:
            return
        try:
            async with session.post(f"{site}/api/desk/disconnect", json={"token": token}, timeout=aiohttp.ClientTimeout(total=5)):
                pass
        except (aiohttp.ClientError, TimeoutError):
            pass
