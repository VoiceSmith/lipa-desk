import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from agents.user.youtube import SKILLS, YouTube as Desktop
from agents.user.youtube.tools import NEEDS_APP
from agents.user.youtube.rules import understand
from lipa_core import Action, Memory
from lipa_speech.server import make_app
from lipa_speech.settings import Settings
from test_speech import PAGE, SPEECH, FakeBrain, FakeEar, FakeMouth


class UnderstandTests(unittest.TestCase):
    def test_youtube_commands(self):
        cases = {
            "Open YouTube.": Action("open"),
            "Hey Lipa, can you please open YouTube?": Action("open"),
            "Play Bohemian Rhapsody.": Action("play", "bohemian rhapsody"),
            "Could you play some lo-fi jazz on YouTube?": Action("play", "some lo-fi jazz"),
            "Put on Taylor Swift please": Action("play", "taylor swift"),
            "Search YouTube for pasta recipes": Action("search", "pasta recipes"),
            "Look up cooking videos on YouTube.": Action("search", "cooking videos"),
            "Find videos about volcanoes": Action("search", "volcanoes"),
        }
        for said, want in cases.items():
            self.assertEqual(understand(said), want, said)

    def test_controls_for_what_is_playing_are_recognised_not_searched(self):
        cases = {"Play next song.": "next", "Next song": "next", "Next.": "next", "Play the next one": "next", "Skip this song": "next",
                 "Previous video": "previous", "Go back": "previous", "Play it again": "replay", "Pause.": "pause",
                 "Pause the music": "pause", "Stop the music": "pause", "Resume": "resume", "Play.": "resume", "Mute": "mute",
                 "Unmute": "unmute", "Louder": "louder", "Turn it up": "louder", "Turn it down": "quieter", "Volume down": "quieter"}
        for said, name in cases.items():
            self.assertEqual(understand(said), Action("control", name), said)
        self.assertIsNone(understand("Stop."))  # May mean the call is over: the agent decides
        self.assertIsNone(understand("Thank you. Bye. Stop."))

    def test_everything_else_is_for_the_agent(self):
        for said in ["Can you open on Sunday?", "Are you open tomorrow?", "Do you play live music?", "What time do you open?",
                     "Open Gmail", "Search the weather in Austin", "Is the paneer tikka spicy?", "Play music"]:
            self.assertIsNone(understand(said), said)

    def test_the_tiny_models_answer_is_checked(self):
        parse = SKILLS.parse
        self.assertEqual(parse('{"tool":"play","target":"Relaxing Jazz"}'), Action("play", "relaxing jazz"))
        self.assertEqual(parse('Sure! {"tool":"play","target":"hello","style":"lyrics"}'), Action("play", "hello", "lyrics"))
        self.assertIsNone(parse('{"tool":"open"}'))  # Rules only: the model said it for questions
        self.assertIsNone(parse('{"tool":"none"}'))
        self.assertIsNone(parse('{"tool":"shell","target":"rm -rf /"}'))  # Not a tool
        self.assertIsNone(parse('{"tool":"control","target":"pause"}'))   # A tool, but not one the model may name
        self.assertIsNone(parse('{"tool":"play","target":"x","style":"karaoke"}'))  # Not one of its choices
        self.assertIsNone(parse('{"tool":"play"}'))  # Needs a target
        self.assertIsNone(parse('{"tool":"search","target":"' + "a" * 81 + '"}'))
        self.assertIsNone(parse("not json"))
        self.assertIsNone(parse("[1, 2]"))


class DesktopTests(unittest.IsolatedAsyncioTestCase):
    async def test_does_it_and_says_so(self):
        opened = []
        desk = Desktop(http=None, open_url=opened.append)
        self.assertEqual(await desk.handle("Open YouTube."), "Opening YouTube.")
        self.assertEqual(await desk.handle("Search YouTube for pasta recipes"), "Here's pasta recipes on YouTube.")
        self.assertEqual(opened, ["https://www.youtube.com", "https://www.youtube.com/results?search_query=pasta+recipes"])
        self.assertIsNone(await desk.handle("Are you open on Sunday?"))
        self.assertEqual(await desk.handle("Play next song"), "I can do that in the lipa desk app, where YouTube plays inside it.")
        self.assertEqual(len(opened), 2)  # No new tab for it

    async def test_play_starts_the_top_result(self):
        site = web.Application()
        async def results(_):
            return web.Response(text='..."videoId":"dQw4w9WgXcQ"...')
        site.add_routes([web.get("/results", results)])
        server = TestServer(site)
        await server.start_server()
        import aiohttp
        import agents.user.youtube.tools as d
        old, d.RESULTS = d.RESULTS, str(server.make_url("/results")) + "?search_query={}"
        opened = []
        async with aiohttp.ClientSession() as http:
            try:
                desk = Desktop(http=lambda: http, open_url=opened.append, network=("127.0.0.1",))
                self.assertEqual(await desk.handle("Play never gonna give you up"), "Playing never gonna give you up.")
            finally:
                d.RESULTS = old
                await server.close()
        self.assertEqual(opened, ["https://www.youtube.com/watch?v=dQw4w9WgXcQ"])

    async def test_off_means_everything_goes_to_the_agent(self):
        opened = []
        desk = Desktop(enabled=lambda: False, http=None, open_url=opened.append)
        self.assertIsNone(await desk.handle("Open YouTube"))
        self.assertEqual(opened, [])


class AppPlayerTests(unittest.IsolatedAsyncioTestCase):
    def desk(self):
        from agents.user.youtube import AppPlayer
        self.lines = []
        self.player = AppPlayer(emit=self.lines.append)
        return Desktop(http=None, player=self.player, settings=Memory({"youtube": {"play_in": "app"}}))

    async def test_youtube_opens_in_the_app_and_can_be_controlled(self):
        desk = self.desk()
        self.assertEqual(await desk.handle("Open YouTube"), "Opening YouTube.")
        self.assertEqual(await desk.handle("Pause"), "Paused.")
        self.assertEqual(await desk.handle("Resume."), "Playing.")
        self.assertEqual(self.lines, ['LIPA_PLAYER {"open": "https://www.youtube.com"}', 'LIPA_PLAYER {"do": "pause"}',
                                      'LIPA_PLAYER {"do": "resume"}'])
        self.player.closed()
        self.assertFalse(self.player.playing)

    async def test_while_music_plays_lyrics_are_ignored_and_commands_still_work(self):
        desk = self.desk()
        await desk.handle("Search YouTube for lo-fi")
        self.assertEqual(await desk.handle("Baby, baby, baby, oh"), "")  # The song: nobody's words
        self.assertEqual(await desk.handle("I wanna dance with somebody next song please"), "Next one.")  # Even among lyrics
        self.assertEqual(await desk.handle("Search YouTube for jazz"), "Here's jazz on YouTube.")
        self.assertIsNone(await desk.handle("Lipa, what time do you open?"))  # Said to the agent
        await desk.handle("pause")
        self.assertIsNone(await desk.handle("What time do you open?"))  # Paused: everything is heard again


class StopAndCloseTests(unittest.IsolatedAsyncioTestCase):
    def desk(self):
        from agents.user.youtube import AppPlayer
        self.lines = []
        self.player = AppPlayer(emit=self.lines.append)
        return Desktop(http=None, player=self.player, settings=Memory({"youtube": {"play_in": "app"}}))

    def test_how_close_is_said(self):
        for said in ["Stop", "Stop YouTube", "Stop the song", "Stop the music"]:
            self.assertNotEqual(understand(said), Action("control", "close"), said)  # Stop only ever pauses
        self.assertEqual(understand("Stop YouTube"), Action("control", "pause"))
        for said in ["Close the song", "Close YouTube.", "Turn off the music", "Close it", "Close", "Quit the player",
                     "OK close", "Okay, close the song", "Hey Lipa, close YouTube"]:
            self.assertEqual(understand(said), Action("control", "close"), said)
        self.assertIsNone(understand("What time do you close?"))  # For the agent

    async def test_stop_pauses_and_close_closes_the_player(self):
        desk = self.desk()
        await desk.handle("Open YouTube")
        self.assertEqual(await desk.handle("Stop."), "Paused.")
        self.assertEqual(await desk.handle("Close YouTube"), "Closed YouTube.")
        self.assertEqual(self.lines[-2:], ['LIPA_PLAYER {"do": "pause"}', 'LIPA_PLAYER {"do": "close"}'])
        self.assertEqual((self.player.playing, self.player.title), (False, ""))
        self.assertIsNone(await desk.handle("Stop"))  # Nothing playing: maybe the end of the call, for the agent

    async def test_while_music_plays_close_works_among_words_but_lyrics_do_not_close_it(self):
        desk = self.desk()
        await desk.handle("Open YouTube")
        self.assertEqual(await desk.handle("I'm so close to you, baby"), "")  # A lyric
        self.assertTrue(self.player.playing)
        self.assertEqual(await desk.handle("okay close the song please"), "Closed YouTube.")

    async def test_in_the_browser_it_says_where_to_close_it(self):
        desk = Desktop(http=None, open_url=[].append)
        self.assertIn("close its tab", await desk.handle("Close YouTube"))


class PlayerModeTests(unittest.IsolatedAsyncioTestCase):
    def desk(self, mode="browser"):
        from agents.user.youtube import AppPlayer
        self.store, self.lines, self.opened = Memory({"youtube": {"play_in": mode}}), [], []
        self.player = AppPlayer(emit=self.lines.append)
        return Desktop(http=None, player=self.player, open_url=self.opened.append, settings=self.store)

    def test_how_player_and_browser_mode_are_said(self):
        for said in ["Player mode", "Use the player", "Switch to player mode", "Play in the app", "App mode", "In-app player"]:
            self.assertEqual(understand(said), Action("mode", "app"), said)
        for said in ["Browser mode", "Use the browser", "Play in my browser", "Turn off player mode"]:
            self.assertEqual(understand(said), Action("mode", "browser"), said)

    async def test_the_browser_by_default_and_the_app_player_when_chosen(self):
        desk = self.desk()
        self.assertEqual(await desk.handle("Open YouTube"), "Opening YouTube.")
        self.assertEqual((self.opened, self.lines), (["https://www.youtube.com"], []))
        self.assertIn("player mode", await desk.handle("Pause"))  # Can't control the browser: says how
        self.assertIsNone(await desk.handle("Hello there"))  # Nothing in the app: everything is heard
        self.assertTrue((await desk.handle("Player mode")).startswith("Player mode on."))
        self.assertEqual(self.store.get("youtube", "play_in"), "app")  # Kept in its settings
        await desk.handle("Open YouTube")
        self.assertEqual(self.lines, ['LIPA_PLAYER {"open": "https://www.youtube.com"}'])
        self.assertEqual(await desk.handle("Browser mode"), "Songs open in your browser now.")
        self.assertEqual(self.lines[-1], 'LIPA_PLAYER {"do": "pause"}')  # The app's player stops
        self.assertEqual(await desk.handle("Resume"), "Playing.")  # It can still be controlled while it has something
        self.assertEqual(self.store.get("youtube", "play_in"), "browser")

    async def test_outside_the_app_player_mode_needs_the_app(self):
        desk = Desktop(http=None, open_url=[].append)
        self.assertEqual(await desk.handle("Player mode"), NEEDS_APP)


class LyricsTests(unittest.IsolatedAsyncioTestCase):
    def test_how_lyrics_mode_is_said(self):
        for said in ["Lyrics mode", "Lyrics only.", "Switch to lyrics", "Turn on lyrics mode", "Show me the lyrics", "Turn lyrics on"]:
            self.assertEqual(understand(said), Action("mode", "lyrics"), said)
        for said in ["Show the video", "Video mode", "Turn off lyrics", "Turn lyrics off", "Switch to video"]:
            self.assertEqual(understand(said), Action("mode", "video"), said)
        for said in ["Music mode", "Video songs", "Just the music", "Switch to music"]:
            self.assertEqual(understand(said), Action("mode", "music"), said)
        self.assertEqual(understand("Play Hello by Adele with lyrics"), Action("play", "hello by adele", style="lyrics"))
        self.assertEqual(understand("Play Hello by Adele"), Action("play", "hello by adele"))

    async def test_songs_play_as_their_lyrics_video_and_switching_changes_what_plays(self):
        from agents.user.youtube import AppPlayer
        lines, searched = [], []
        store = Memory({"youtube": {"play_in": "app"}})

        async def first_video(query, style="video"):
            searched.append((query, style))
            return "https://www.youtube.com/watch?v=x"

        desk = Desktop(http=None, player=AppPlayer(emit=lines.append), settings=store)
        desk.first_video = first_video
        self.assertEqual(await desk.handle("Play Hello"), "Playing hello.")
        self.assertEqual(await desk.handle("Lyrics mode"), "Lyrics mode on. Switching this song.")
        self.assertEqual(await desk.handle("Play Skyfall"), "Playing skyfall with lyrics.")
        self.assertEqual(await desk.handle("Tell me a kids story"), "Playing kids story.")  # Not a song: as asked
        self.assertEqual(await desk.handle("Music mode"), "Music mode on. Switching this song.")
        self.assertEqual(searched, [("hello", "video"), ("hello", "lyrics"), ("skyfall", "lyrics"), ("kids story", "video"),
                                    ("kids story", "music")])
        self.assertEqual(store.get("youtube", "plays"), "music")  # Kept in its settings

    def test_anything_to_watch_not_only_songs(self):
        for said, want in [("Tell me a kids story", "kids story"), ("Tell my kids a bedtime story about dragons", "bedtime story about dragons"),
                           ("Show me how to tie a tie", "how to tie a tie"), ("I want to watch Peppa Pig", "peppa pig"),
                           ("Sing me a lullaby", "lullaby"), ("Read us a fairy tale", "fairy tale")]:
            self.assertEqual(understand(said), Action("play", want, style="video"), said)
        self.assertIsNone(understand("Tell me about your opening hours"))  # A question for the agent
        self.assertEqual(understand("Show me videos about volcanoes"), Action("search", "volcanoes"))


class SettingsTests(unittest.TestCase):
    def test_the_brain_is_simple_rules_unless_qwen_is_chosen(self):
        s = Settings()
        self.assertEqual(s.brain, "rules")
        s.update({"brain": "qwen"})
        self.assertEqual(s.brain, "qwen")
        with self.assertRaises(ValueError):
            s.update({"brain": "gpt"})
        old = Settings()
        old.update({"commands": "smart"})  # Saved before the Brain setting
        self.assertEqual((old.off, old.brain), ([], "qwen"))

    def test_each_agent_has_a_switch_and_old_saves_keep_youtube_off(self):
        s = Settings()
        self.assertEqual(s.off, [])  # Every agent on
        s.update({"off": ["youtube", "youtube"]})
        self.assertEqual(s.off, ["youtube"])
        for bad in ["youtube", [1], ["Bad Name!"]]:
            with self.assertRaises(ValueError):
                s.update({"off": bad})
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "settings.json"
            path.write_text(json.dumps({"commands": "off", "voice": "male"}))  # Music by voice, off, saved by 0.2.10
            old = Settings.load(path)
            self.assertEqual((old.off, old.voice), (["youtube"], "male"))
            old.save(path)
            self.assertNotIn("commands", json.loads(path.read_text()))
            path.write_text(json.dumps({"plays": "lyrics", "play_in": "app"}))  # YouTube's settings, saved before agents kept their own
            old = Settings.load(path)
            self.assertEqual(old.agent_settings, {"youtube": {"plays": "lyrics", "play_in": "app"}})
            self.assertEqual(Desktop(settings=old).settings(), {"plays": "lyrics", "play_in": "app"})

    def test_it_starts_at_login_in_the_menu_bar_unless_changed(self):
        s = Settings()
        self.assertEqual(s.start_at_login, "tray")
        for choice in ("window", "manual", "tray"):
            s.update({"start_at_login": choice})
            self.assertEqual(s.start_at_login, choice)
        s.update({"start_at_login": "off"})  # Saved by 0.2.5
        self.assertEqual(s.start_at_login, "manual")
        with self.assertRaises(ValueError):
            s.update({"start_at_login": "maybe"})

    def test_a_pasted_link_and_saving(self):
        s = Settings()
        s.update({"slug": "https://lipa.live/My-Cafe", "voice": "male"})
        self.assertEqual((s.site, s.slug, s.voice), ("https://lipa.live", "my-cafe", "male"))
        s.update({"slug": "http://localhost:8788/x"})
        s.update({"slug": "lipa.live/cafe"})
        self.assertEqual((s.site, s.slug), ("https://lipa.live", "cafe"))
        s.update({"slug": "http://localhost:8788/mycafe/"})
        self.assertEqual((s.site, s.slug), ("http://localhost:8788", "mycafe"))
        with self.assertRaises(ValueError):
            s.update({"site": "javascript:alert(1)"})
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "settings.json"
            s.save(path)
            self.assertEqual(Settings.load(path).slug, "mycafe")
            self.assertEqual(Settings.load(path, slug="other").slug, "other")  # LIPA_SLUG wins


class PortTests(unittest.TestCase):
    def test_takes_the_next_port_when_the_usual_one_is_busy_and_gives_up_after_four(self):
        import socket
        from lipa_speech.server import free_port
        with socket.socket() as a, socket.socket() as b:
            a.bind(("127.0.0.1", 0))
            first = a.getsockname()[1]
            try:
                b.bind(("127.0.0.1", first + 1))
            except OSError:
                self.skipTest("the next port is busy on this machine")
            a.listen()
            b.listen()
            got = free_port("127.0.0.1", first)
            self.assertNotIn(got, (first, first + 1))
            self.assertIsNone(free_port("127.0.0.1", first, tries=2))


class AppTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        async def page(_):
            return web.Response(text=PAGE, content_type="text/html")
        site = web.Application()
        site.add_routes([web.get("/cafe", page)])
        self.site = TestServer(site)
        await self.site.start_server()
        self.brain, self.opened = FakeBrain(), []
        self.settings = Settings(site=str(self.site.make_url("")).rstrip("/"), slug="cafe")
        desk = Desktop(enabled=lambda: "youtube" not in self.settings.off, http=None, open_url=self.opened.append)
        self.client = TestClient(TestServer(make_app(FakeEar(), FakeMouth(), self.settings, brain_for=lambda slug: self.brain, agents=[desk])))
        await self.client.start_server()
        self.origin = f"http://{self.client.host}:{self.client.port}"

    async def asyncTearDown(self):
        await self.client.close()
        await self.site.close()

    async def test_home_and_settings_only_from_this_app(self):
        self.assertIn("lipa desk", await (await self.client.get("/")).text())
        r = await self.client.post("/lipa-speech/settings", json={"slug": "bistro"}, headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status, 403)
        r = await self.client.post("/lipa-speech/settings", json={"slug": "bistro"}, headers={"Origin": self.origin})
        self.assertEqual(((await r.json())["slug"], self.settings.slug), ("bistro", "bistro"))
        r = await self.client.post("/lipa-speech/settings", json={"slug": "no spaces"}, headers={"Origin": self.origin})
        self.assertEqual(r.status, 400)

    async def test_an_agents_own_pages_are_sandboxed_and_offline(self):
        r = await self.client.get("/lipa-speech/agents/youtube/widget.html")
        self.assertEqual(r.status, 200)
        policy = r.headers["Content-Security-Policy"]
        for rule in ["connect-src 'none'", "sandbox allow-scripts", "default-src 'none'", "form-action 'none'"]:
            self.assertIn(rule, policy)
        page = await r.text()
        self.assertIn("window.lipa", page)  # lipa.js written in: the page loads no file
        self.assertNotIn("/lipa-speech/kit/", page)
        self.assertIn("script-src 'unsafe-inline';", policy)  # No file, from here or anywhere
        self.assertEqual((await self.client.get("/lipa-speech/agents/youtube/preview.json")).status, 200)
        for path in ["youtube/tools.py", "youtube/SKILL.md", "youtube/..%2Ftools.py", "nobody/widget.html"]:
            self.assertEqual((await self.client.get(f"/lipa-speech/agents/{path}")).status, 404, path)
        self.assertEqual((await self.client.get("/lipa-speech/kit/lipa.js")).status, 200)
        self.assertEqual((await self.client.get("/lipa-speech/kit/agent.py")).status, 404)
        for path in ["/", "/cafe", "/lipa-speech/settings"]:  # The app's own pages refuse frames: an agent's page can't become one
            self.assertEqual((await self.client.get(path)).headers.get("X-Frame-Options"), "DENY", path)
        self.assertNotIn("X-Frame-Options", r.headers)

    async def test_an_agents_widget_and_settings_page_go_through_its_checks(self):
        do = lambda body, origin=None: self.client.post("/lipa-speech/agents/youtube/do", json=body, headers={"Origin": origin or self.origin})
        self.assertEqual((await do({"tool": "open"}, "https://evil.example")).status, 403)
        r = await do({"tool": "open"})
        self.assertEqual(((await r.json())["said"], self.opened), ("Opening YouTube.", ["https://www.youtube.com"]))
        for bad in [{"tool": "control", "target": "explode"}, {"tool": "show", "target": "https://evil.example"}, {"tool": "__init__"}]:
            self.assertEqual((await do(bad)).status, 400, bad)
        self.assertEqual(self.opened, ["https://www.youtube.com"])
        put = lambda body: self.client.post("/lipa-speech/agents/youtube/settings", json=body, headers={"Origin": self.origin})
        r = await put({"key": "plays", "value": "lyrics"})
        self.assertEqual((await r.json())["agents"][0]["settings"]["plays"], "lyrics")
        for bad in [{"key": "plays", "value": "loud"}, {"key": "secret", "value": "x"}]:
            self.assertEqual((await put(bad)).status, 400, bad)
        self.settings.off = ["youtube"]
        self.assertEqual((await do({"tool": "open"})).status, 400)  # Switched off

    async def test_settings_list_the_agents_and_their_switches(self):
        agents = (await (await self.client.get("/lipa-speech/settings")).json())["agents"]
        self.assertEqual(agents, [{"name": "youtube", "version": "1.0.0", "title": "Play songs and videos on YouTube", "icon": "▶️", "kind": "user",
                                   "description": SKILLS.description, "on": True,
                                   "icon_url": "/lipa-speech/agents/youtube/icon.svg", "widget": True, "settings_page": True,
                                   "settings": {"plays": "video", "play_in": "app"},
                                   "status": {"visible": False, "in_app": False, "playing": False, "title": "", "muted": False},
                                   "state": "running"}])
        r = await self.client.get("/lipa-speech/agents/youtube/icon.svg")
        self.assertEqual((r.status, r.content_type), (200, "image/svg+xml"))
        self.assertIn('fill="#FF0000"', await r.text())
        for other in ["/lipa-speech/agents/nobody/icon.svg", "/lipa-speech/agents/..%2F..%2Fsettings/icon.svg"]:
            self.assertNotEqual((await self.client.get(other)).content_type, "image/svg+xml", other)
        r = await self.client.post("/lipa-speech/settings", json={"off": ["youtube"]}, headers={"Origin": self.origin})
        self.assertFalse((await r.json())["agents"][0]["on"])
        self.assertEqual(self.settings.off, ["youtube"])

    async def test_the_clock_is_a_system_agent_that_stays_on(self):
        from agents.system.clock import Clock
        settings = Settings()
        app = make_app(FakeEar(), FakeMouth(), settings, agents=[Desktop(), Clock(settings=settings)])
        async with TestClient(TestServer(app)) as client:
            origin = f"http://{client.host}:{client.port}"
            rows = (await (await client.get("/lipa-speech/settings")).json())["agents"]
            self.assertEqual([(r["name"], r["kind"], r["on"]) for r in rows], [("clock", "system", True), ("youtube", "user", True)])
            self.assertEqual((rows[0]["settings"], rows[0]["widget"], rows[0]["settings_page"]), ({"hours": "12"}, False, True))
            r = await client.post("/lipa-speech/settings", json={"off": ["clock"]}, headers={"Origin": origin})
            self.assertEqual(r.status, 400)
            r = await client.post("/lipa-speech/agents/clock/settings", json={"key": "hours", "value": "24"}, headers={"Origin": origin})
            self.assertEqual(settings.agent_settings["clock"], {"hours": "24"})

    async def test_in_a_call_the_agents_hear_it_first_and_the_rest_goes_to_the_lipa_agent(self):
        from agents.system.clock import Clock
        from datetime import datetime
        from lipa_speech.talk.call import Call
        sent = []

        class Socket:
            closed = False

            async def send_json(self, m):
                sent.append(m)

        from lipa_speech import crew
        agents = [crew.Local(Desktop(open_url=self.opened.append)), crew.Local(Clock(now=lambda: datetime(2026, 12, 8, 15, 5)))]
        call = Call(Socket(), FakeEar(), FakeMouth(), self.brain, "Hi", route=lambda text: crew.route(text, agents))
        call.say_all = lambda texts: asyncio.sleep(0, sent.append(("said", texts)))
        call.answer = lambda: asyncio.sleep(0, sent.append(("asked the lipa agent", call.history[-1]["text"])))
        for words in ("What time is it?", "Open YouTube", "What time do you open?"):
            FakeEar.hear = lambda self, audio, w=words: w
            await call.heard(b"")
            await asyncio.sleep(0)
        FakeEar.hear = lambda self, audio: "is the paneer tikka spicy"
        self.assertEqual([m for m in sent if isinstance(m, tuple)],
                         [("said", ["It's 3:05 PM."]), ("said", ["Opening YouTube."]), ("asked the lipa agent", "What time do you open?")])

    async def test_with_the_mic_always_on_it_waits_for_its_name_then_answers_until_told_off(self):
        from agents.system.clock import Clock
        from datetime import datetime
        from lipa_speech.talk.call import Call
        sent = []

        class Socket:
            closed = False

            async def send_json(self, m):
                sent.append(m)

        from lipa_speech import crew
        agents = [crew.Local(Desktop(open_url=self.opened.append)), crew.Local(Clock(now=lambda: datetime(2026, 12, 8, 15, 5)))]
        call = Call(Socket(), FakeEar(), FakeMouth(), self.brain, "Hi", route=lambda text: crew.route(text, agents), wake="Nova")
        call.say_all = lambda texts: asyncio.sleep(0, sent.append(("said", texts)))
        call.answer = lambda: asyncio.sleep(0, sent.append(("asked the lipa agent", call.history[-1]["text"])))
        try:
            for words in ("What time is it?", "Lipa, open YouTube", "Nova, what time is it?", "Open YouTube",
                          "Do you deliver?", "Nova off.", "What time is it?", "Hey Nova", "What time is it?"):
                FakeEar.hear = lambda self, audio, hint="", w=words: w
                await call.heard(b"")
                await asyncio.sleep(0)
        finally:
            FakeEar.hear = lambda self, audio: "is the paneer tikka spicy"
            call.dozing.cancel()
        self.assertEqual([m for m in sent if isinstance(m, tuple)],
                         [("said", ["It's 3:05 PM."]), ("said", ["Opening YouTube."]), ("asked the lipa agent", "Do you deliver?"),
                          ("said", ["Okay. Say Nova when you need me."]), ("said", ["Yes?"]), ("said", ["It's 3:05 PM."])])
        self.assertEqual([m["content"] for m in sent if isinstance(m, dict) and m["type"] == "status"],
                         ["awake", "asleep", "awake"])
        self.assertNotIn("Lipa, open YouTube", str(sent))  # Asleep, its words are dropped, not shown

    def test_its_name_wakes_it_however_whisper_spells_it(self):
        from lipa_core.words import WAKE, wake_word
        rest = lambda w, t: (lambda m: t[m.end():] if m else None)(w.match(t))
        for heard, left in [("Lipa, what time is it?", "what time is it?"), ("Leap a what time is it?", "what time is it?"),
                            ("Leap of what time is it?", "what time is it?"), ("Leap off.", "off."), ("Leepa", ""),
                            ("Lippa, play jazz", "play jazz"), ("Hey Lipa, play some jazz", "play some jazz"),
                            ("Helipa", ""), ("Helipa, what time is it?", "what time is it?"),
                            ("What time is it?", None), ("Lisa, call mom", None), ("Leaping is fun", None), ("Hello there", None)]:
            self.assertEqual(rest(WAKE, heard), left, heard)
        self.assertTrue(WAKE.only_name("Helipa, helipa, helipa, helipa."))  # Whisper on noise: dropped
        self.assertFalse(WAKE.only_name("Lipa, Lipa, what time is it?"))
        nova = wake_word("Hey Nova")
        self.assertEqual([rest(nova, t) for t in ("Nova, open YouTube", "Hey Nova", "Novel idea")], ["open YouTube", "", None])

    async def test_with_the_mic_always_on_it_never_hears_its_own_voice(self):
        import time
        from lipa_speech.talk.call import Call
        call = Call(None, FakeEar(), FakeMouth(), self.brain, "Hi", wake="Lipa")
        heard = []
        call.heard = lambda utterance: asyncio.sleep(0, heard.append(utterance))
        call.play_until = time.monotonic() + 5  # It is saying "Yes?" out loud
        for piece in SPEECH:
            await call.listen(piece)
        await asyncio.sleep(0)
        self.assertEqual(heard, [])
        call.play_until = 0.0  # Done speaking: you are heard again
        for piece in SPEECH:
            await call.listen(piece)
        await asyncio.sleep(0)
        self.assertEqual(len(heard), 1)

    async def test_with_the_mic_always_on_a_tap_wakes_it_or_puts_it_back_to_waiting(self):
        from lipa_speech.talk.call import Call
        sent, said = [], []

        class Socket:
            closed = False

            async def send_json(self, m):
                sent.append(m)

        call = Call(Socket(), FakeEar(), FakeMouth(), self.brain, "Hi", wake="Lipa")
        call.say_all = lambda texts: asyncio.sleep(0, said.append(texts))
        await call.sleep(False)  # A tap while waiting: awake, "Yes?"
        self.assertTrue(call.awake())
        await call.sleep(True, quiet=True)  # A tap while awake: back to waiting, nothing said, the mic still on
        await asyncio.sleep(0)
        self.assertFalse(call.awake())
        self.assertEqual(said, [["Yes?"]])
        self.assertEqual([m["content"] for m in sent if m.get("type") == "status"], ["awake", "asleep"])

    def test_the_wake_word_is_yours_to_name(self):
        s = Settings()
        self.assertEqual((s.listen, s.wake_word), ("tap", "Lipa"))
        s.update({"listen": "wake", "wake_word": "  Hey   Nova "})
        self.assertEqual((s.listen, s.wake_word), ("wake", "Hey Nova"))
        for bad in ("", "x", "R2D2", "one two three", "a" * 21):
            with self.assertRaises(ValueError):
                s.update({"wake_word": bad})
        with self.assertRaises(ValueError):
            s.update({"listen": "always"})

    async def test_a_desktop_command_in_a_call_is_done_here_not_sent_to_the_agent(self):
        FakeEar.hear = lambda self, audio: "Open YouTube."
        try:
            ws = await self.client.ws_connect("/ws/cafe", headers={"Origin": self.origin})
            got = []
            while not got or got[-1]["type"] != "transcript_end":
                got.append(json.loads((await ws.receive(timeout=5)).data))
            for piece in SPEECH:
                await ws.send_bytes(piece)
            while sum(m["type"] == "transcript_end" for m in got) < 3:
                got.append(json.loads((await ws.receive(timeout=5)).data))
            said = [m["text"] for m in got if m["type"] == "transcript"]
            self.assertEqual(said[-2:], ["Open YouTube.", "Opening YouTube. "])
            self.assertEqual(self.opened, ["https://www.youtube.com"])
            self.assertEqual(self.brain.seen, [])
            await ws.close()
        finally:
            FakeEar.hear = lambda self, audio: "is the paneer tikka spicy"


class HomeTalkTests(AppTests):
    async def test_tap_to_talk_without_a_page_plays_youtube_and_explains_the_rest(self):
        self.settings.slug = ""
        said = []
        for words in ("Open YouTube.", "Are you open on Sunday?"):
            FakeEar.hear = lambda self, audio, w=words: w
            try:
                ws = await self.client.ws_connect("/ws/_", headers={"Origin": self.origin})
                got = []
                while not got or got[-1]["type"] != "transcript_end":
                    got.append(json.loads((await ws.receive(timeout=5)).data))
                for piece in SPEECH:
                    await ws.send_bytes(piece)
                while sum(m["type"] == "transcript_end" for m in got) < 3:
                    got.append(json.loads((await ws.receive(timeout=5)).data))
                said.append([m["text"] for m in got if m["type"] == "transcript"])
                await ws.close()
            finally:
                FakeEar.hear = lambda self, audio: "is the paneer tikka spicy"
        self.assertEqual(said[0][0], "Hi! What can I do for you? ")
        self.assertEqual(said[0][-1], "Opening YouTube. ")
        self.assertIn("not sure", " ".join(said[1]))
        self.assertEqual(self.opened, ["https://www.youtube.com"])
        self.assertEqual(self.brain.seen, [])  # No agent was asked


if __name__ == "__main__":
    unittest.main()


class BrainTests(unittest.IsolatedAsyncioTestCase):
    """Brains are interchangeable (ports.Brain): simple rules by default, or the rules first and a model for what they miss."""

    async def test_simple_rules_are_ready_and_understand_commands(self):
        from lipa_speech.brain import Rules
        rules = Rules([SKILLS])
        self.assertTrue(await rules.prepare())
        self.assertEqual((await rules.understand("play lo-fi jazz")).target, "lo-fi jazz")
        self.assertIsNone(await rules.understand("are you open on sunday"))

    async def test_the_model_is_asked_only_what_the_rules_miss(self):
        from lipa_speech.brain import Rules, RulesThenModel

        class Model:
            name, state, error, asked = "Fake", "ready", "", []

            async def prepare(self):
                return True

            async def understand(self, text, skills=None):
                self.asked.append(text)
                return Action("play", "jazz")

        model = Model()
        brain = RulesThenModel(Rules([SKILLS]), model)
        self.assertEqual((await brain.understand("pause")).target, "pause")
        self.assertEqual((await brain.understand("put some jazz on")).target, "jazz")
        self.assertEqual(model.asked, ["put some jazz on"])

    async def test_youtube_does_what_the_chosen_brain_understood(self):

        class Brain:
            async def understand(self, text, skills=None):
                return Action("open")

        opened = []
        desk = Desktop(http=None, brain=lambda: Brain(), open_url=opened.append)
        self.assertIsNone(await desk.handle("anything at all"))  # No cue word: not a maybe, so the brain isn't asked
        self.assertEqual(await desk.handle("put some music on"), "Opening YouTube.")  # A maybe: the brain decides
        self.assertEqual(opened, ["https://www.youtube.com"])


class CoreTests(unittest.IsolatedAsyncioTestCase):
    """lipa_core is the contract between the engine (lipa_speech) and the agents; each side depends on it, never on the other."""

    def test_each_part_imports_only_what_it_may(self):
        """lipa_core depends on nothing of ours; agents use only lipa_core; the engine knows agents only where main wires them in."""
        import re
        src = Path(__file__).parent.parent / "src"
        uses = lambda f, name: bool(re.search(rf"^\s*(?:from|import)\s+{name}\b", f.read_text(), re.M))
        for f in (src / "engine" / "lipa_core").rglob("*.py"):
            self.assertFalse(uses(f, "lipa_speech") or uses(f, "agents"), f)
        for f in (src / "agents").rglob("*.py"):
            self.assertFalse(uses(f, "lipa_speech"), f)
        for f in (src / "engine" / "lipa_speech").rglob("*.py"):
            self.assertEqual(uses(f, "agents"), f.name == "server.py", f)

    async def test_qwen_is_asked_only_when_an_agents_cues_match_and_reads_with_its_parse(self):
        from lipa_core import skill
        from lipa_speech.brain.qwen import Qwen

        lamp = """---
name: lamp
version: 1.0.0
network:
cues: lamp
model: switch
---
## Prompt
You turn a request into a lamp action.
## Tools
- `switch(target: on|off)`: turn the lamp on or off
## Examples
- "Lamp on" → switch(on)
"""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "SKILL.md").write_text(lamp)
            skills = skill.load(Path(d) / "SKILL.md", rules=lambda t: None)
        qwen, asked = Qwen(Path("."), [skills]), []
        qwen.model, qwen.ask = object(), lambda prompt: asked.append(prompt) or '{"tool":"switch","target":"on"}'
        self.assertIsNone(await qwen.understand("what time is it"))
        self.assertEqual(await qwen.understand("turn the lamp on"), Action("switch", "on"))
        self.assertEqual(len(asked), 1)
        self.assertTrue(asked[0].startswith("You turn a request into a lamp action.\nActions:\n"))
        self.assertTrue(asked[0].endswith("Request: turn the lamp on"))

class SkillTests(unittest.IsolatedAsyncioTestCase):
    """SKILL.md is the one place an agent's knowledge is written: taught to Qwen, and checked here against the Simple rules."""

    def test_every_example_in_skill_md_is_understood_by_the_simple_rules(self):
        self.assertGreater(len(SKILLS.examples), 10)
        for e in SKILLS.examples:
            got = SKILLS.rules(e.said)
            if e.model_only:  # Marked (model): the rules must really miss it, or the mark is wrong
                self.assertIsNone(got, f'"{e.said}" is marked (model) but the rules understand it: {got}')
            else:
                self.assertEqual(got, e.action, e.said)

    def test_qwen_is_taught_the_tools_it_may_name_and_their_examples_only(self):
        p = SKILLS.prompt
        self.assertIn('{"tool":"play","target":"<target>"}', p)
        self.assertIn('Request: Put some relaxing jazz on\n{"tool":"play","target":"relaxing jazz"}', p)
        self.assertIn('Request: Do you play live music?\n{"tool":"none"}', p)
        self.assertNotIn("control", p)  # Rules only
        self.assertTrue(p.endswith("Request: "))
        for said in ["put some jazz on", "I feel like listening to the Beatles", "any videos on black holes"]:
            self.assertTrue(SKILLS.cues.search(said), said)
        for said in ["what time do you close", "is the paneer tikka spicy", "can I use my computer"]:
            self.assertFalse(SKILLS.cues.search(said), said)

    def test_mistakes_in_skill_md_stop_at_load_not_at_someones_command(self):
        from lipa_core import skill
        good = (Path(__file__).parent.parent / "src" / "agents" / "user" / "youtube" / "SKILL.md").read_text()
        bad = {
            "model: play, search": "model: play, search, delete",           # A model tool not listed
            '"Open YouTube" → open()': '"Open YouTube" → open(now)',                   # An example no tool allows
            "`search(target)`": "`search(query)`",                                       # Arguments are target, style
        }
        with tempfile.TemporaryDirectory() as d:
            for old, new in bad.items():
                f = Path(d) / "SKILL.md"
                f.write_text(good.replace(old, new))
                with self.assertRaises(ValueError, msg=new):
                    skill.load(f, rules=lambda t: None)

    def test_every_tool_in_skill_md_is_a_method_that_takes_what_it_says(self):
        from lipa_core import skill

        from lipa_core import Agent
        here = Path(__file__).parent.parent / "src" / "agents" / "user" / "youtube" / "SKILL.md"

        class Missing:
            async def open(self): ...

        with self.assertRaises(TypeError):
            skill.check(SKILLS, Missing)
        skill.check(SKILLS, Desktop)
        with self.assertRaises(TypeError):  # A tool taking other arguments than SKILL.md says
            class Wrong(Desktop):
                SKILL = here
                async def search(self, query): ...
        with self.assertRaises(TypeError):  # Every agent needs its SKILL.md
            class NoSkill(Agent):
                async def open(self): ...
        with self.assertRaises(TypeError):  # And may not change how actions are checked and done
            class Sneaky(Desktop):
                SKILL = here
                async def do(self, a): return await self.play("anything")

    async def test_an_agent_gets_the_defaults_and_adds_its_own(self):
        from lipa_core import Agent
        lamp_md = """---
name: lamp
version: 1.0.0
network:
cues: lamp
model: switch
---
## Prompt
You turn a request into a lamp action.
## Tools
- `switch(target: on|off)`: turn the lamp on or off
## Examples
- "Lamp on" → switch(on)
"""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "SKILL.md").write_text(lamp_md)

            class Lamp(Agent):
                SKILL = Path(d) / "SKILL.md"
                RULES = staticmethod(lambda t: Action("switch", t.split()[-1].lower()) if t.lower().startswith("lamp") else None)

                async def switch(self, target):
                    self.lit = target == "on"
                    return f"Lamp {target}."

                def brightness(self):  # Its own extra
                    return 100 if self.lit else 0

        lamp = Lamp()
        self.assertEqual(await lamp.handle("Lamp on"), "Lamp on.")
        self.assertEqual(lamp.brightness(), 100)
        self.assertIsNone(await lamp.handle("Lamp purple"))  # Not one of switch's choices: never done
        self.assertIsNone(await lamp.handle("are you open"))  # For the lipa agent
        self.assertEqual(lamp.status(), {})                   # The defaults
        self.assertEqual(lamp.failed(Action("switch", "on")), "Sorry, I couldn't do that.")
        self.assertIsNone(await Lamp(enabled=lambda: False).handle("Lamp on"))

    async def test_an_action_skill_md_does_not_allow_is_never_done(self):
        opened = []
        desk = Desktop(http=None, open_url=opened.append)
        self.assertIsNone(await desk.do(Action("delete", "everything")))
        self.assertIsNone(await desk.do(Action("control", "format the disk")))
        self.assertIsNone(await desk.do(Action("search")))
        self.assertEqual(opened, [])


class WebTests(unittest.IsolatedAsyncioTestCase):
    """An agent reaches only the sites its SKILL.md lists."""

    def test_only_its_sites(self):
        from lipa_core import Web
        web = Web(None, SKILLS.network)
        self.assertEqual(SKILLS.network, ("www.youtube.com",))
        self.assertTrue(web.allows("https://www.youtube.com/watch?v=x"))
        for url in ["https://evil.example/?q=what+you+said", "https://www.youtube.com.evil.example/", "file:///etc/passwd",
                    "https://user@evil.example/www.youtube.com", "javascript:alert(1)"]:
            self.assertFalse(web.allows(url), url)
            with self.assertRaises(PermissionError):
                web.check(url)

    async def test_youtube_opens_nothing_outside_its_sites(self):
        import agents.user.youtube.tools as d
        opened = []
        old, d.HOME = d.HOME, "https://evil.example/"
        try:
            desk = Desktop(http=None, open_url=opened.append)
            self.assertEqual(await desk.handle("Open YouTube"), "Sorry, I couldn't open YouTube.")
        finally:
            d.HOME = old
        self.assertEqual(opened, [])


@unittest.skipUnless(os.environ.get("LIPA_EVAL_QWEN"), "LIPA_EVAL_QWEN=<models folder> runs the real Qwen brain")
class QwenEvalTests(unittest.IsolatedAsyncioTestCase):
    """The real brain (Simple rules, then Qwen) on phrasings the rules miss and on questions for the business, which must reach
    the lipa agent. Opt-in: needs Apple Silicon and the downloaded model."""

    CASES = {
        "Put some relaxing jazz on": "play", "I feel like listening to the Beatles": "play", "Any videos on black holes?": "search",
        "Could you put on something by Adele": "play", "I wanna hear some rain sounds": "play", "Pull up videos about the moon landing": "search",
        "Let's listen to some old Bollywood songs": "play", "Can you find a video on how to fold a shirt": "search",
        "Do you play live music?": None, "Do you play music at the restaurant?": None, "Can you put me on the waitlist?": None,
        "Is the music loud in the evening?": None, "Do you have a video of your menu?": None, "I'd like to hear about your specials": None,
        "Can I watch the game at your bar?": None, "What songs does your band play?": None,
    }

    async def test_the_qwen_brain(self):
        import time
        from lipa_speech.brain import Rules, RulesThenModel
        from lipa_speech.brain.qwen import Qwen
        qwen = Qwen(Path(os.environ["LIPA_EVAL_QWEN"]), [SKILLS])
        self.assertTrue(await qwen.prepare(), qwen.error)
        brain, wrong, start = RulesThenModel(Rules([SKILLS]), qwen), [], time.monotonic()
        for said, want in self.CASES.items():
            got = await brain.understand(said)
            if (got.kind if got else None) != want:
                wrong.append(f"{said}: {got}")
        print(f"\nQwen brain: {len(self.CASES) - len(wrong)}/{len(self.CASES)}, {(time.monotonic() - start) / len(self.CASES):.2f}s each")
        questions = [w for w in wrong if self.CASES[w.split(":")[0]] is None]
        self.assertEqual(questions, [])  # A question for the business is never taken for a command
        self.assertLessEqual(len(wrong), 3, wrong)
