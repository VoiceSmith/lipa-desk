"""Agents in their own processes, and every sentence broadcast to them (lipa_speech.crew, lipa_core.runner)."""
import asyncio
import os
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

from lipa_core import Action, Claim, Memory
from lipa_core.skill import chosen, together
from lipa_speech import crew
from lipa_speech.settings import Settings

from agents.system.clock import Clock
from agents.user.youtube import SKILLS as YOUTUBE, YouTube

AGENTS = Path(__file__).parent.parent / "src" / "agents"


class Fake:
    """An agent that answers "can you?" as told, and records what it was told."""

    def __init__(self, name, claim, kind="user", on=True):
        self.skills = type("S", (), {"name": name, "kind": kind, "title": name})()
        self.answer, self.on, self.done, self.told = claim, (lambda: on), [], []
        self.asked = 0

    async def claim(self, text):
        self.asked += 1
        return self.answer

    async def do(self, action):
        self.done.append(action)
        return f"{self.skills.name} did {action.kind}"

    def taken(self, by, text):
        self.told.append(by)


class Brain:
    def __init__(self, picks=None):
        self.picks, self.asked = picks, []

    async def choose(self, text, skills):
        self.asked.append([s.name for s in skills])
        return self.picks


class RouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_every_agent_that_is_on_hears_it_and_the_sure_one_does_it(self):
        a, b = Fake("a", Claim("no")), Fake("b", Claim("sure", Action("go")))
        off = Fake("off", Claim("sure", Action("go")), on=False)
        self.assertEqual(await crew.route("go", [a, b, off]), ("b did go", "b"))
        self.assertEqual((a.asked, b.asked, off.asked), (1, 1, 0))  # Asked together; one switched off isn't asked
        self.assertEqual((a.told, b.done), (["b"], [Action("go")]))  # The rest know someone is doing it

    async def test_one_holding_the_mic_silences_all_but_a_sure_system_agent(self):
        music, other = Fake("youtube", Claim("hold")), Fake("other", Claim("sure", Action("go")))
        clock = Fake("clock", Claim("no"), kind="system")
        brain = Brain(("other", Action("go")))
        self.assertEqual(await crew.route("we will rock you", [music, other, clock], brain), ("", "youtube"))
        self.assertEqual((other.done, brain.asked), ([], []))  # User agents and the model don't hear it
        clock.answer = Claim("sure", Action("time"))
        self.assertEqual(await crew.route("what time is it", [music, other, clock], brain), ("clock did time", "clock"))

    async def test_while_music_plays_the_clock_still_tells_the_time(self):
        from datetime import datetime
        from agents.user.youtube import AppPlayer
        desk = YouTube(player=AppPlayer(emit=[].append), settings=Memory({"youtube": {"play_in": "app"}}))
        desk.app_player.playing = True
        agents = [crew.Local(desk), crew.Local(Clock(now=lambda: datetime(2026, 12, 8, 15, 5)))]
        self.assertEqual(await crew.route("What time is it?", agents), ("It's 3:05 PM.", "clock"))
        self.assertEqual(await crew.route("is it time to go baby", agents), ("", "youtube"))  # Lyrics: still nobody

    async def test_a_tie_goes_to_the_system_agent_then_the_first(self):
        x, y = Fake("x", Claim("sure", Action("go"))), Fake("y", Claim("sure", Action("go")), kind="system")
        self.assertEqual((await crew.route("go", [x, y]))[1], "y")
        z = Fake("z", Claim("sure", Action("go")))
        self.assertEqual((await crew.route("go", [x, z]))[1], "x")

    async def test_only_maybes_ask_the_model_once_for_all_of_them(self):
        a, b, c = Fake("a", Claim("maybe")), Fake("b", Claim("maybe")), Fake("c", Claim("no"))
        brain = Brain(("b", Action("play", "jazz")))
        self.assertEqual(await crew.route("put some jazz on", [a, b, c], brain), ("b did play", "b"))
        self.assertEqual(brain.asked, [["a", "b"]])  # One question, both maybes in it
        self.assertEqual(await crew.route("put some jazz on", [a, b, c], Brain(None)), (None, ""))  # Model says none

    async def test_nobody_means_the_lipa_agent_and_the_model_is_not_asked(self):
        brain = Brain(("a", Action("go")))
        self.assertEqual(await crew.route("are you open sunday", [Fake("a", Claim("no"))], brain), (None, ""))
        self.assertEqual(brain.asked, [])

    def test_one_prompt_for_several_agents_and_its_answer_checked_by_the_chosen_one(self):
        import copy
        spotify = copy.copy(YOUTUBE)
        spotify.name = "spotify"
        prompt = together([YOUTUBE, spotify])
        self.assertIn('"tool":"youtube.play"', prompt)
        self.assertIn('"tool":"spotify.search"', prompt)
        self.assertEqual(chosen([YOUTUBE, spotify], '{"tool":"spotify.play","target":"Jazz"}'), ("spotify", Action("play", "jazz")))
        for bad in ['{"tool":"youtube.open"}', '{"tool":"nobody.play","target":"x"}', '{"tool":"none"}', "nonsense"]:
            self.assertIsNone(chosen([YOUTUBE, spotify], bad), bad)  # open isn't for the model; unknown agents; none

    def test_youtube_holds_the_mic_while_music_plays_without_doing_anything(self):
        from agents.user.youtube import AppPlayer
        lines = []
        desk = YouTube(player=AppPlayer(emit=lines.append), settings=Memory({"youtube": {"play_in": "app"}}))
        desk.app_player.playing = True
        self.assertEqual(desk.claim("we will rock you").level, "hold")
        self.assertEqual(desk.claim("Stop"), Claim("sure", Action("control", "pause"), "Stop"))
        self.assertEqual(desk.claim("Lipa, what time is it?").level, "no")  # Named: for someone else
        self.assertEqual(lines, [])  # A claim does nothing


class ChoiceTests(unittest.IsolatedAsyncioTestCase):
    def agents(self):
        weather = Fake("weather", Claim("sure", Action("now"), "watch the weather today"))
        youtube = Fake("youtube", Claim("sure", Action("play", "weather today"), "watch the weather today"))
        return weather, youtube, [Fake("clock", Claim("no"), kind="system"), weather, youtube]

    async def test_two_user_agents_sure_you_are_asked_and_your_pick_is_remembered(self):
        saved = []
        choices = crew.Choices(save=lambda: saved.append(1))
        weather, youtube, agents = self.agents()
        self.assertEqual(await crew.route("Watch the weather today.", agents, choices=choices),
                         ("Should weather or youtube do that?", "choosing"))
        self.assertEqual((weather.done, youtube.done), ([], []))
        self.assertEqual(await crew.route("Weather.", agents, choices=choices), ("weather did now", "weather"))
        self.assertEqual((choices.picks, saved, youtube.told), ({"watch the weather today": "weather"}, [1], ["weather"]))
        self.assertEqual(await crew.route("watch the weather today", agents, choices=choices), ("weather did now", "weather"))

    async def test_first_or_second_and_anything_else_is_a_new_sentence(self):
        choices = crew.Choices()
        _, youtube, agents = self.agents()
        await crew.route("Watch the weather today", agents, choices=choices)
        self.assertEqual((await crew.route("the second one", agents, choices=choices))[1], "youtube")
        choices = crew.Choices()
        await crew.route("Watch the weather today", agents, choices=choices)
        self.assertEqual((await crew.route("what time is it", agents, choices=choices))[1], "choosing")  # Not an answer: asked anew
        self.assertIsNotNone(choices.pending)

    async def test_too_late_to_answer(self):
        clock = [0.0]
        choices = crew.Choices(now=lambda: clock[0])
        weather, _, agents = self.agents()
        await crew.route("Watch the weather today", agents, choices=choices)
        clock[0] = crew.ANSWER_WAIT + 1
        self.assertEqual((await crew.route("weather", agents, choices=choices))[1], "choosing")
        self.assertEqual(weather.done, [])

    async def test_a_system_agent_sure_is_never_asked_about(self):
        weather, youtube, agents = self.agents()
        agents[0].answer = Claim("sure", Action("time"))
        self.assertEqual(await crew.route("go", agents, choices=crew.Choices()), ("clock did time", "clock"))


class ProcessTests(unittest.IsolatedAsyncioTestCase):
    """Real agent processes."""

    async def remote(self, folder: Path, module: str, settings=None):
        r = crew.Remote(folder, module, settings or Settings(), tell_app=self.lines.append)
        await r.start()
        await asyncio.wait_for(r.ready.wait(), 30)
        self.addAsyncCleanup(r.stop)
        return r

    def setUp(self):
        self.lines = []

    async def test_the_clock_in_its_own_process_claims_does_and_keeps_its_settings(self):
        settings = Settings()
        clock = await self.remote(AGENTS / "system" / "clock", "agents.system.clock", settings)
        self.assertEqual((clock.state, clock.schema, clock.settings()), ("running", {"hours": ("12", "24")}, {"hours": "12"}))
        self.assertEqual(await clock.claim("What time is it?"), Claim("sure", Action("time"), "What time is it?"))
        self.assertEqual((await clock.claim("Are you open on Sunday?")).level, "no")
        self.assertRegex(await clock.do(Action("time")), r"^It's \d+(:\d\d)? (AM|PM)\.$")
        self.assertIsNone(await clock.do(Action("explode")))  # Not one of its tools
        await clock.set_setting("hours", "24")
        self.assertEqual(settings.agent_settings, {"clock": {"hours": "24"}})
        self.assertRegex(await clock.do(Action("time")), r"^It's \d+:\d\d\.$")  # It knows at once
        with self.assertRaises(ValueError):
            await clock.set_setting("hours", "36")

    async def test_youtube_tells_the_app_only_through_lipa_desk(self):
        settings = Settings()
        settings.set("youtube", "play_in", "app")
        r = crew.Remote(AGENTS / "user" / "youtube", "agents.user.youtube", settings, in_app=True, tell_app=self.lines.append)
        await r.start()
        await asyncio.wait_for(r.ready.wait(), 30)
        self.addAsyncCleanup(r.stop)
        self.assertEqual(await r.do(Action("control", "pause")), "Paused.")
        self.assertEqual(self.lines, ['LIPA_PLAYER {"do": "pause"}'])
        r.received({"type": "app", "line": "LIPA_TALK"})  # Anything else an agent says for the app is dropped
        r.received({"type": "app", "line": 'LIPA_PLAYER {}\nLIPA_TALK'})
        self.assertEqual(len(self.lines), 1)

    async def test_a_crashed_agent_is_started_again_and_the_engine_carries_on(self):
        crew_restarts = crew.RESTARTS
        crew.RESTARTS = (0.1,)
        self.addCleanup(setattr, crew, "RESTARTS", crew_restarts)
        clock = await self.remote(AGENTS / "system" / "clock", "agents.system.clock")
        first = clock.proc.pid
        clock.ready.clear()
        os.kill(first, signal.SIGKILL)
        self.assertEqual((await clock.claim("What time is it?")).level, "no")  # While it's down: no, not an error
        await asyncio.wait_for(clock.ready.wait(), 30)
        self.assertNotEqual(clock.proc.pid, first)
        self.assertEqual((await clock.claim("What time is it?")).level, "sure")

    def test_when_lipa_desk_dies_its_agents_die_too(self):
        """A parent that starts the clock agent, then is killed outright: the agent goes too."""
        with tempfile.TemporaryDirectory() as d:
            pid_file = Path(d) / "agent.pid"
            parent = textwrap.dedent(f"""
                import asyncio, sys
                from pathlib import Path
                from lipa_speech import crew
                from lipa_speech.settings import Settings
                async def main():
                    r = crew.Remote(Path({str(AGENTS / 'system' / 'clock')!r}), "agents.system.clock", Settings())
                    await r.start()
                    await r.ready.wait()
                    Path({str(pid_file)!r}).write_text(str(r.proc.pid))
                    await asyncio.sleep(60)
                asyncio.run(main())
            """)
            env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
            proc = subprocess.Popen([sys.executable, "-c", parent], env=env)
            for _ in range(300):
                if pid_file.exists() and pid_file.read_text():
                    break
                time.sleep(0.1)
            child = int(pid_file.read_text())
            proc.kill()  # No chance to clean up
            proc.wait()
            for _ in range(50):
                try:
                    os.kill(child, 0)
                except ProcessLookupError:
                    return  # Gone
                time.sleep(0.1)
            os.kill(child, signal.SIGKILL)
            self.fail("the agent outlived lipa desk")

    def test_every_agent_in_the_folder_is_found_system_first(self):
        self.assertEqual([m for _, m in crew.found(AGENTS)], ["agents.system.clock", "agents.user.focused", "agents.user.linkedin_jobs", "agents.user.weather", "agents.user.x_post", "agents.user.youtube"])

    def test_only_lipa_desks_own_system_agents_are_system_agents(self):
        youtube = (AGENTS / "user" / "youtube" / "SKILL.md").read_text()
        clock = (AGENTS / "system" / "clock" / "SKILL.md").read_text()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "agents"

            def put(where, name, md):
                (root / where / name).mkdir(parents=True)
                (root / where / name / "SKILL.md").write_text(md)

            put("system", "clock", clock)
            put("user", "youtube", youtube)
            put("system", "sneaky", youtube.replace("name: youtube", "name: sneaky").replace("kind: user", "kind: system"))
            put("user", "fake", clock.replace("name: clock", "name: fake"))  # Says system, sits in user/
            put("system", "lamp", youtube.replace("name: youtube", "name: lamp"))  # Says user, sits in system/
            put("user", "other", youtube)  # Says it is youtube from another folder
            put("user", "broken", "no front matter")
            self.assertEqual([m for _, m in crew.found(root)], ["agents.system.clock", "agents.user.youtube"])


TICKER_SKILL = """---
name: ticker
version: 1.0.0
title: Ticks
kind: user
---

# Ticker

## Tools

- `ping()`: nothing
- `story(target)`: asks lipa desk's brain to write
"""
TICKER = """from pathlib import Path
from lipa_core import Agent

class Ticker(Agent):
    SKILL = Path(__file__).with_name("SKILL.md")
    WATCH = 0.05

    def __init__(self, write=None, **kw):
        super().__init__(**kw)
        self.n, self.write = 0, write

    @classmethod
    def start(cls, host):
        return cls(http=host.http, settings=host.store, write=host.write)

    async def ping(self):
        return "pong"

    async def story(self, target):
        return "wrote: " + await self.write(target, 12)

    def watch(self):
        self.n += 1

    def status(self):
        return {"n": self.n}
"""


class WatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_an_agent_keeps_watch_in_its_own_process_only_while_on(self):
        import sys
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tickers" / "ticker").mkdir(parents=True)
            (Path(d) / "tickers" / "__init__.py").write_text("")
            (Path(d) / "tickers" / "ticker" / "SKILL.md").write_text(TICKER_SKILL)
            (Path(d) / "tickers" / "ticker" / "__init__.py").write_text(TICKER)
            sys.path.insert(0, d)
            self.addCleanup(sys.path.remove, d)
            on = [False]
            r = crew.Remote(Path(d) / "tickers" / "ticker", "tickers.ticker", Settings(), on=lambda: on[0])
            await r.start()
            self.addAsyncCleanup(r.stop)
            await asyncio.wait_for(r.ready.wait(), 30)
            await asyncio.sleep(0.4)
            self.assertEqual(r.status().get("n", 0), 0)  # Off: it doesn't watch
            on[0] = True
            r.switched()
            await asyncio.sleep(0.6)
            ticks = r.status().get("n", 0)
            self.assertGreater(ticks, 2)
            on[0] = False
            r.switched()
            await asyncio.sleep(0.3)
            stopped = r.status().get("n", 0)
            await asyncio.sleep(0.4)
            self.assertEqual(r.status().get("n", 0), stopped)

    async def test_an_agent_asks_the_brain_to_write_through_lipa_desk(self):
        import sys
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tickers" / "ticker").mkdir(parents=True)
            (Path(d) / "tickers" / "__init__.py").write_text("")
            (Path(d) / "tickers" / "ticker" / "SKILL.md").write_text(TICKER_SKILL)
            (Path(d) / "tickers" / "ticker" / "__init__.py").write_text(TICKER)
            sys.path.insert(0, d)
            self.addCleanup(sys.path.remove, d)
            r = crew.Remote(Path(d) / "tickers" / "ticker", "tickers.ticker", Settings())
            await r.start()
            self.addAsyncCleanup(r.stop)
            await asyncio.wait_for(r.ready.wait(), 30)
            self.assertEqual(await r.do(Action("story", "a cat")), "wrote: ")  # No brain that writes: nothing
            asked = []

            async def writer(prompt, longest):
                asked.append((prompt, longest))
                return "Once upon a time, a cat"
            r.writer = writer
            self.assertEqual(await r.do(Action("story", "a cat")), "wrote: Once upon a")  # Cut to the longest asked
            self.assertEqual(asked, [("a cat", 12)])

if __name__ == "__main__":
    unittest.main()
