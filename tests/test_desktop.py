import json
import tempfile
import unittest
from pathlib import Path

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from lipa_speech.youtube.commands import NEEDS_APP, Action, Desktop, understand
from lipa_speech.server import make_app
from lipa_speech.settings import Settings
from lipa_speech.brain.qwen import parse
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
        self.assertEqual(parse('{"kind":"play","target":"Relaxing Jazz"}'), Action("play", "relaxing jazz"))
        self.assertEqual(parse('{"kind":"open"}'), Action("open"))
        self.assertIsNone(parse('{"kind":"none"}'))
        self.assertIsNone(parse('{"kind":"shell","target":"rm -rf /"}'))
        self.assertIsNone(parse("not json"))


class DesktopTests(unittest.IsolatedAsyncioTestCase):
    async def test_does_it_and_says_so(self):
        opened = []
        desk = Desktop(mode=lambda: "rules", http=None, open_url=opened.append)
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
        import lipa_speech.youtube.commands as d
        old, d.RESULTS = d.RESULTS, str(server.make_url("/results")) + "?search_query={}"
        opened = []
        async with aiohttp.ClientSession() as http:
            try:
                desk = Desktop(mode=lambda: "rules", http=lambda: http, open_url=opened.append)
                self.assertEqual(await desk.handle("Play never gonna give you up"), "Playing never gonna give you up.")
            finally:
                d.RESULTS = old
                await server.close()
        self.assertEqual(opened, ["https://www.youtube.com/watch?v=dQw4w9WgXcQ"])

    async def test_off_means_everything_goes_to_the_agent(self):
        opened = []
        desk = Desktop(mode=lambda: "off", http=None, open_url=opened.append)
        self.assertIsNone(await desk.handle("Open YouTube"))
        self.assertEqual(opened, [])


class AppPlayerTests(unittest.IsolatedAsyncioTestCase):
    def desk(self):
        from lipa_speech.youtube.commands import AppPlayer
        self.lines = []
        self.player = AppPlayer(emit=self.lines.append)
        return Desktop(mode=lambda: "rules", http=None, player=self.player)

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
        from lipa_speech.youtube.commands import AppPlayer
        self.lines = []
        self.player = AppPlayer(emit=self.lines.append)
        return Desktop(mode=lambda: "rules", http=None, player=self.player)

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
        desk = Desktop(mode=lambda: "rules", http=None, open_url=[].append)
        self.assertIn("close its tab", await desk.handle("Close YouTube"))


class PlayerModeTests(unittest.IsolatedAsyncioTestCase):
    def desk(self, mode="browser"):
        from lipa_speech.youtube.commands import AppPlayer
        self.state, self.lines, self.opened = {"in_app": mode == "app"}, [], []
        self.player = AppPlayer(emit=self.lines.append)
        return Desktop(mode=lambda: "rules", http=None, player=self.player, open_url=self.opened.append,
                       in_app=lambda: self.state["in_app"], set_in_app=lambda on: self.state.update(in_app=on))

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
        self.assertTrue(self.state["in_app"])
        await desk.handle("Open YouTube")
        self.assertEqual(self.lines, ['LIPA_PLAYER {"open": "https://www.youtube.com"}'])
        self.assertEqual(await desk.handle("Browser mode"), "Songs open in your browser now.")
        self.assertEqual(self.lines[-1], 'LIPA_PLAYER {"do": "pause"}')  # The app's player stops
        self.assertEqual(await desk.handle("Resume"), "Playing.")  # It can still be controlled while it has something
        self.assertFalse(self.state["in_app"])

    async def test_outside_the_app_player_mode_needs_the_app(self):
        desk = Desktop(mode=lambda: "rules", http=None, open_url=[].append)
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
        from lipa_speech.youtube.commands import AppPlayer
        lines, saved, searched = [], [], []
        state = {"plays": "video"}

        async def first_video(query, style="video"):
            searched.append((query, style))
            return "https://www.youtube.com/watch?v=x"

        desk = Desktop(mode=lambda: "rules", http=None, player=AppPlayer(emit=lines.append),
                       plays=lambda: state["plays"], set_plays=lambda style: (state.update(plays=style), saved.append(style)))
        desk.first_video = first_video
        self.assertEqual(await desk.handle("Play Hello"), "Playing hello.")
        self.assertEqual(await desk.handle("Lyrics mode"), "Lyrics mode on. Switching this song.")
        self.assertEqual(await desk.handle("Play Skyfall"), "Playing skyfall with lyrics.")
        self.assertEqual(await desk.handle("Tell me a kids story"), "Playing kids story.")  # Not a song: as asked
        self.assertEqual(await desk.handle("Music mode"), "Music mode on. Switching this song.")
        self.assertEqual(searched, [("hello", "video"), ("hello", "lyrics"), ("skyfall", "lyrics"), ("kids story", "video"),
                                    ("kids story", "music")])
        self.assertEqual(saved, ["lyrics", "music"])  # Kept in Settings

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
        old = Settings(commands="smart")  # Saved before the Brain setting
        old.update({})
        self.assertEqual((old.commands, old.brain), ("rules", "qwen"))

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
        desk = Desktop(mode=lambda: self.settings.commands, http=None, open_url=self.opened.append)
        self.client = TestClient(TestServer(make_app(FakeEar(), FakeMouth(), self.settings, brain_for=lambda slug: self.brain, desktop=desk)))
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
        self.assertEqual(said[0][0], "Hi! Ask me to play something on YouTube. ")
        self.assertEqual(said[0][-1], "Opening YouTube. ")
        self.assertIn("YouTube", said[1][-1])
        self.assertEqual(self.opened, ["https://www.youtube.com"])
        self.assertEqual(self.brain.seen, [])  # No agent was asked


if __name__ == "__main__":
    unittest.main()


class BrainTests(unittest.IsolatedAsyncioTestCase):
    """Brains are interchangeable (ports.Brain): simple rules by default, or the rules first and a model for what they miss."""

    async def test_simple_rules_are_ready_and_understand_commands(self):
        from lipa_speech.brain import Rules
        rules = Rules()
        self.assertTrue(await rules.prepare())
        self.assertEqual((await rules.understand("play lo-fi jazz")).target, "lo-fi jazz")
        self.assertIsNone(await rules.understand("are you open on sunday"))

    async def test_the_model_is_asked_only_what_the_rules_miss(self):
        from lipa_speech.brain import Rules, RulesThenModel
        from lipa_speech.youtube.commands import Action

        class Model:
            name, state, error, asked = "Fake", "ready", "", []

            async def prepare(self):
                return True

            async def understand(self, text):
                self.asked.append(text)
                return Action("play", "jazz")

        model = Model()
        brain = RulesThenModel(Rules(), model)
        self.assertEqual((await brain.understand("pause")).target, "pause")
        self.assertEqual((await brain.understand("put some jazz on")).target, "jazz")
        self.assertEqual(model.asked, ["put some jazz on"])

    async def test_youtube_does_what_the_chosen_brain_understood(self):
        from lipa_speech.youtube.commands import Action

        class Brain:
            async def understand(self, text):
                return Action("open")

        opened = []
        desk = Desktop(mode=lambda: "rules", http=None, brain=lambda: Brain(), open_url=opened.append)
        self.assertEqual(await desk.handle("anything at all"), "Opening YouTube.")
        self.assertEqual(opened, ["https://www.youtube.com"])
