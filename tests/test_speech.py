import json
import unittest

import numpy as np
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from lipa_speech.talk.call import next_piece, spoken
from lipa_speech.server import greeting_of, make_app
from lipa_speech.settings import Settings
from lipa_speech.voice.turns import RATE, Turns, pcm16_to_float

PAGE = '<html><script type="application/json" id="lipa-page">{"slug":"cafe","profile":{"name":"Cafe","assistantName":"Mia","greeting":"Hi, Mia here."}}</script></html>'


class FakeEar:
    def load(self):
        pass

    def hear(self, audio):
        return "is the paneer tikka spicy"


class FakeMouth:
    def load(self):
        pass

    def speak(self, text, voice="female"):
        return b"\x01\x00" * 10, 24000


class FakeBrain:
    def __init__(self):
        self.seen = []

    async def reply(self, messages):
        self.seen.append(list(messages))
        for piece in ["Yes, the **Paneer Tikka** is spicy. ", "It's $7.50."]:
            yield piece


def pcm(seconds, level):
    t = np.arange(int(RATE * seconds)) / RATE
    return (np.sin(2 * np.pi * 220 * t) * level * 32767).astype("<i2").tobytes()


SPEECH = [pcm(0.3, 0.0)] + [pcm(0.1, 0.3)] * 6 + [pcm(0.1, 0.0)] * 8  # Quiet, half a second of talk, a pause


class PiecesTests(unittest.TestCase):
    def test_speech_then_a_pause_is_one_utterance(self):
        turns = Turns()
        out = [u for u in (turns.feed(pcm16_to_float(p)) for p in SPEECH) if u is not None]
        self.assertEqual(len(out), 1)

    def test_a_click_is_not_words(self):
        turns = Turns()
        self.assertTrue(all(turns.feed(pcm16_to_float(p)) is None for p in [pcm(0.05, 0.3)] + [pcm(0.1, 0.0)] * 8))

    def test_chat_text_is_said_without_markdown_or_urls(self):
        self.assertEqual(spoken("See **our menu** at [the menu](https://x.y/m) or https://x.y"),
                         "See our menu at the menu or the link in the chat")

    def test_replies_are_spoken_in_whole_sentences(self):
        self.assertEqual(next_piece("Yes, the Paneer Tikka is spicy. It's", True), "Yes, the Paneer Tikka is spicy. ")
        self.assertEqual(next_piece("Short. More", False), "")

    def test_the_greeting_comes_from_the_page(self):
        self.assertEqual(greeting_of(PAGE), "Hi, Mia here.")
        self.assertIn("Lipa", greeting_of("<html></html>"))


class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        async def page(_):
            return web.Response(text=PAGE, content_type="text/html")

        async def chat(request):
            self.chat_origin, self.chat_auth = request.headers.get("Origin"), request.headers.get("Authorization")
            return web.Response(text="streamed answer")

        self.left = []

        async def pair(request):  # The lipa site's side of pairing: code GOOD-CODE is for mycafe
            slug = {"GOOD-CODE": "mycafe", "CAFE-CODE": "cafe"}.get((await request.json()).get("code"))
            if not slug:
                return web.json_response({"error": "That code is wrong or has run out."}, status=400)
            return web.json_response({"token": "ldt_secret", "slug": slug, "name": "My cafe"})

        async def unpair(request):
            self.left.append((await request.json()).get("token"))
            return web.json_response({"ok": True})

        site = web.Application()
        site.add_routes([web.get("/cafe", page), web.post("/api/chat/cafe", chat), web.post("/api/desk/connect", pair),
                         web.post("/api/desk/disconnect", unpair)])
        self.site = TestServer(site)
        await self.site.start_server()
        self.brain = FakeBrain()
        base = str(self.site.make_url("")).rstrip("/")
        self.asked, self.allow = [], True

        async def confirm(name, page):  # The app's Allow / Deny window
            self.asked.append((name, page))
            return self.allow
        self.client = TestClient(TestServer(make_app(FakeEar(), FakeMouth(), Settings(site=base, slug="cafe"),
                                                     brain_for=lambda slug: self.brain, confirm=confirm)))
        await self.client.start_server()
        self.base = base

    async def asyncTearDown(self):
        await self.client.close()
        await self.site.close()

    async def test_settings_show_the_engines_parts(self):
        parts = (await (await self.client.get("/lipa-speech/settings")).json())["parts"]
        self.assertTrue(parts["connected"]["name"].endswith("/cafe"))  # Only connected, lipa.live answers questions
        self.assertIsNone(parts["ears"])  # A fake ear names no model
        self.assertEqual(parts["brain"]["chosen"], "rules")
        self.assertEqual(parts["brain"]["qwen"]["name"], "Qwen2.5 0.5B")
        self.assertFalse(parts["brain"]["qwen"]["possible"])  # No desktop here: Qwen can't be chosen
        r = await self.client.post("/lipa-speech/settings", json={"brain": "qwen"}, headers={"Origin": f"http://{self.client.host}:{self.client.port}"})
        self.assertEqual(r.status, 400)

    def test_each_model_is_described_from_the_models_list(self):
        from lipa_speech import models
        ears = models.described("whisper-mac", None)
        self.assertEqual((ears["name"], ears["license"], ears["downloaded"], ears["default"]), ("Whisper small", "MIT", False, True))

    async def test_the_page_and_its_chat_pass_through_unchanged(self):
        r = await self.client.get("/cafe")
        self.assertEqual(await r.text(), PAGE)
        r = await self.client.post("/api/chat/cafe", json={"messages": [{"role": "user", "text": "hi"}]})
        self.assertEqual(await r.text(), "streamed answer")
        self.assertEqual((self.chat_origin, self.chat_auth), (None, None))  # Not paired: no token, and no Origin pretended

    async def test_a_paired_app_sends_its_token_with_the_chat(self):
        r = await self.client.post("/lipa-speech/connect", data='{"slug": "cafe", "code": "CAFE-CODE"}', headers={"Origin": self.base})
        self.assertEqual(r.status, 200)
        r = await self.client.post("/api/chat/cafe", json={"messages": [{"role": "user", "text": "hi"}]})
        self.assertEqual((await r.text(), self.chat_origin, self.chat_auth), ("streamed answer", None, "Bearer ldt_secret"))

    async def test_pairing_asks_you_first_and_a_no_keeps_what_was_paired(self):
        ok = await self.client.post("/lipa-speech/connect", data='{"slug": "cafe", "name": "Mia", "code": "CAFE-CODE"}', headers={"Origin": self.base})
        self.assertEqual((ok.status, self.asked[-1][0], self.asked[-1][1].endswith("/cafe")), (200, "Mia", True))
        self.allow = False
        r = await self.client.post("/lipa-speech/connect", data='{"slug": "mycafe", "code": "GOOD-CODE"}', headers={"Origin": self.base})
        self.assertEqual(((await r.json())["error"], r.status), ("Not paired: it was declined in lipa desk.", 403))
        self.assertEqual(self.left, [])  # The pairing it had is kept
        r = await self.client.post("/api/chat/cafe", json={"messages": [{"role": "user", "text": "hi"}]})
        self.assertEqual(self.chat_auth, "Bearer ldt_secret")

    async def test_only_asked_for_by_this_computers_own_address(self):
        for host in ("evil.example", "evil.example:8046", "127.0.0.1.evil.example"):  # A web name made to point here
            r = await self.client.post("/lipa-speech/connect", data='{"slug": ""}', headers={"Origin": self.base, "Host": host})
            self.assertEqual(r.status, 403, host)
        r = await self.client.post("/lipa-speech/connect", data='{"slug": ""}', headers={"Origin": self.base, "Host": "localhost:8046"})
        self.assertEqual(r.status, 200)

    async def test_lipa_finds_it_and_other_websites_cannot_read_it(self):
        r = await self.client.get("/lipa-speech/status", headers={"Origin": self.base})
        body = await r.json()
        self.assertEqual((body["app"], body["ready"], r.headers.get("Access-Control-Allow-Origin")), ("lipa-speech", True, self.base))
        r = await self.client.get("/lipa-speech/status", headers={"Origin": "https://evil.example"})
        self.assertNotIn("Access-Control-Allow-Origin", r.headers)

    async def test_lipa_connects_it_to_a_page_and_other_websites_cannot(self):
        r = await self.client.post("/lipa-speech/connect", data='{"slug": "mycafe"}', headers={"Origin": self.base})
        self.assertEqual(r.status, 400)  # No code: no pairing
        r = await self.client.post("/lipa-speech/connect", data='{"slug": "mycafe", "code": "BAD"}', headers={"Origin": self.base})
        self.assertEqual(((await r.json())["error"], r.headers.get("Access-Control-Allow-Origin")), ("That code is wrong or has run out.", self.base))
        r = await self.client.post("/lipa-speech/connect", data='{"slug": "other", "code": "GOOD-CODE"}', headers={"Origin": self.base})
        self.assertEqual((await r.json())["error"], "That code is for another page.")
        r = await self.client.post("/lipa-speech/connect", data='{"slug": "mycafe", "code": "GOOD-CODE"}', headers={"Origin": self.base})
        self.assertEqual((r.status, (await r.json())["connected"], r.headers.get("Access-Control-Allow-Origin")), (200, "mycafe", self.base))
        self.assertNotIn("ldt_secret", await (await self.client.get("/lipa-speech/settings")).text())  # Never shown
        r = await self.client.get("/lipa-speech/status", headers={"Origin": self.base})
        self.assertEqual((await r.json())["connected"], "mycafe")
        r = await self.client.post("/lipa-speech/connect", data='{"slug": "other"}', headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status, 403)
        r = await self.client.get("/lipa-speech/status", headers={"Origin": "https://evil.example"})
        self.assertNotIn("connected", await r.json())
        r = await self.client.post("/lipa-speech/connect", data='{"slug": "mycafe", "name": "Lipa", "code": "GOOD-CODE"}', headers={"Origin": self.base})
        self.assertEqual((await (await self.client.get("/lipa-speech/settings")).json())["agent"], "Lipa")
        r = await self.client.post("/lipa-speech/talk", headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status, 403)
        r = await self.client.post("/lipa-speech/talk", headers={"Origin": self.base})
        self.assertEqual((r.status, (await (await self.client.get("/lipa-speech/settings")).json())["talks"]), (200, 1))
        r = await self.client.post("/lipa-speech/connect", data='{"slug": ""}', headers={"Origin": self.base})
        self.assertEqual((await r.json())["connected"], "")
        self.assertEqual(self.left, ["ldt_secret", "ldt_secret"])  # Each new pairing and the disconnect told the site
        r = await self.client.post("/lipa-speech/talk", headers={"Origin": self.base})
        self.assertEqual(r.status, 409)  # Not connected
        r = await self.client.options("/lipa-speech/connect", headers={"Origin": self.base})
        self.assertEqual((r.status, r.headers.get("Access-Control-Allow-Private-Network")), (204, "true"))

    async def test_when_the_chat_says_the_visitor_is_done_it_says_goodbye_and_hangs_up(self):
        async def done(messages):
            self.brain.seen.append(list(messages))
            for piece in ["You're welcome, goodbye!", "\x04"]:
                yield piece
        self.brain.reply = done
        host = f"{self.client.host}:{self.client.port}"
        ws = await self.client.ws_connect("/ws/cafe", headers={"Origin": f"http://{host}"})
        got = []
        while not got or got[-1]["type"] != "transcript_end":
            got.append(json.loads((await ws.receive(timeout=5)).data))
        for piece in SPEECH:
            await ws.send_bytes(piece)
        while got[-1] != {"type": "control", "action": "end_call"}:
            got.append(json.loads((await ws.receive(timeout=5)).data))
        said = [m["text"] for m in got if m["type"] == "transcript"]
        self.assertEqual(said[-1], "You're welcome, goodbye! ")  # The chat's own goodbye, the mark never spoken
        await ws.close()

    async def test_the_apps_links_open_only_lipa_live_or_its_github_page(self):
        import lipa_speech.server as server
        opened, old = [], server.webbrowser.open
        server.webbrowser.open = opened.append
        try:
            mine = {"Origin": f"http://{self.client.host}:{self.client.port}"}
            for body in [{"page": "source"}, {}, {"page": "https://evil.example/"}]:
                r = await self.client.post("/lipa-speech/open-lipa", json=body, headers=mine)
                self.assertEqual(r.status, 200)
            r = await self.client.post("/lipa-speech/open-lipa", json={"page": "source"}, headers={"Origin": "https://evil.example"})
            self.assertEqual(r.status, 403)
        finally:
            server.webbrowser.open = old
        self.assertEqual(opened, [server.OPENS["source"], server.OPENS["lipa"], server.OPENS["lipa"]])
        self.assertEqual(server.OPENS["source"], "https://github.com/lipalive/lipa-desk")

    async def test_other_websites_cannot_open_a_call(self):
        r = await self.client.get("/ws/cafe", headers={"Origin": "https://evil.example", "Upgrade": "websocket", "Connection": "Upgrade",
                                                       "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ=="})
        self.assertEqual(r.status, 403)

    async def test_a_call_greets_hears_asks_the_chat_and_speaks_the_answer(self):
        host = f"{self.client.host}:{self.client.port}"
        ws = await self.client.ws_connect("/ws/cafe", headers={"Origin": f"http://{host}"})
        got = []

        async def until(kind, n=1):
            while sum(m["type"] == kind for m in got) < n:
                got.append(json.loads((await ws.receive(timeout=5)).data))

        await until("transcript_end")  # Connected, then the greeting
        self.assertEqual(got[0], {"type": "status", "content": "connected"})
        self.assertEqual(got[1], {"type": "transcript", "role": "assistant", "text": "Hi, Mia here. "})
        for piece in SPEECH:
            await ws.send_bytes(piece)
        await until("transcript_end", 3)  # Their words, then the answer
        said = [m["text"] for m in got if m["type"] == "transcript"]
        self.assertEqual(said[1:], ["is the paneer tikka spicy", "Yes, the Paneer Tikka is spicy. ", "It's $7.50. "])
        self.assertTrue(any(m["type"] == "audio" and m["rate"] == 24000 for m in got))
        self.assertEqual(self.brain.seen[0], [{"role": "assistant", "text": "Hi, Mia here."},  # The chat knows it greeted
                                              {"role": "user", "text": "is the paneer tikka spicy"}])
        await ws.close()


if __name__ == "__main__":
    unittest.main()
