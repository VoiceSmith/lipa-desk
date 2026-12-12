import asyncio
import re
import subprocess
import unittest
from pathlib import Path
from types import SimpleNamespace

from agents.user.focused import SKILLS, Focused
from agents.user.focused import browsers
from agents.user.focused.rules import understand
from agents.user.focused.watch import BREAK, RESET, Tab, Watch, kind_of
from lipa_core import Action, Memory

DAY = "2026-12-09"
T0 = 1_797_000_000.0


def tab(url, front=True, browser="Google Chrome", window=1, index=1):
    return Tab(browser, window, index, url, front)


class Computer:
    """Browsers for the tests: the tabs it is told, and every replacement asked for."""

    def __init__(self, tabs=()):
        self.open, self.replaced, self.problems = list(tabs), [], {}

    def tabs(self):
        return list(self.open)

    def replace(self, t, url):
        self.replaced.append((t, url))
        self.open = [x if x != t else Tab(t.browser, t.window, t.index, url, t.front) for x in self.open]
        return True


def focused(computer, clock, **settings):
    return Focused(home="http://127.0.0.1:8045", computer=computer, now=lambda: clock[0],
                   settings=Memory({"focused": settings}))


class StartsTests(unittest.TestCase):
    def test_it_starts_off_so_a_new_install_asks_nothing_of_the_browsers(self):
        self.assertEqual(SKILLS.starts, "off")


class SimpleRulesTests(unittest.TestCase):
    def test_the_examples_in_its_skill_md(self):
        text = Path(SKILLS_PATH).read_text()
        for said, want in re.findall(r'^- "(.+)" → (.+)$', text, re.M):
            got = understand(said)
            if want == "none":
                self.assertIsNone(got, said)
            else:
                kind, _, target = want.rstrip(")").partition("(")
                self.assertEqual(got, Action(kind, target), said)

    def test_a_user_agent_offline_with_no_model(self):
        self.assertEqual((SKILLS.kind, SKILLS.network, SKILLS.model), ("user", (), ()))

    def test_switching_it_tells_its_process(self):
        from lipa_speech import crew
        from lipa_speech.settings import Settings
        on = [False]
        r = crew.Remote(SKILLS_PATH.parent, "agents.user.focused", Settings(), on=lambda: on[0])
        sent = []
        r.send = sent.append
        r.was_on = False
        r.switched()
        on[0] = True
        r.switched()
        r.switched()
        self.assertEqual(sent, [{"type": "on", "on": True}])


SKILLS_PATH = Path(__file__).parent.parent / "src" / "agents" / "user" / "focused" / "SKILL.md"


class KindTests(unittest.TestCase):
    def test_reels(self):
        for url in ["https://www.youtube.com/shorts/0V_92CXevc8", "https://m.youtube.com/shorts/abc", "https://www.instagram.com/reels/xyz/",
                    "https://www.instagram.com/reel/xyz/", "https://www.facebook.com/reel/123", "https://web.facebook.com/reels/"]:
            self.assertEqual(kind_of(url), "reel", url)

    def test_addictive_sites(self):
        for url in ["https://www.youtube.com/", "https://www.youtube.com/watch?v=abc", "https://www.instagram.com/",
                    "https://www.facebook.com/", "https://www.linkedin.com/feed/", "https://poki.com/en/g/subway-surfers",
                    "https://www.roblox.com/games/1"]:
            self.assertEqual(kind_of(url), "addictive", url)

    def test_every_other_tab_is_ignored(self):
        for url in ["https://mail.google.com/", "https://github.com/lipalive/lipa-desk", "https://music.youtube.com/",
                    "https://x.com/home", "https://www.reddit.com/", "https://www.tiktok.com/", "https://notyoutube.com/shorts/x",
                    "http://127.0.0.1:8045/lipa-speech/agents/focused/tab.html?why=reels", "about:blank", "", "not a url",
                    "https://www.linkedin.com/jobs/search/?keywords=python", "https://www.linkedin.com/jobs/view/123"]:
            self.assertIsNone(kind_of(url), url)


class WatchTests(unittest.TestCase):
    def test_ten_reels_then_addictive_sites_rest(self):
        w, now = Watch(), T0
        for i in range(10):  # Each swipe: the same tab, a new address
            self.assertEqual(w.look([tab(f"https://www.youtube.com/shorts/{i}")], now, DAY, 10, 0), [])
            self.assertEqual(w.look([tab(f"https://www.youtube.com/shorts/{i}")], now + 1, DAY, 10, 0), [])  # The same reel
            now += 2
        eleventh, mail = tab("https://www.youtube.com/shorts/10"), tab("https://mail.google.com/", front=False, index=2)
        self.assertEqual(w.look([eleventh, mail], now, DAY, 10, 0), [(eleventh, "reels")])
        insta = tab("https://www.instagram.com/")
        self.assertEqual(w.look([insta, mail], now + 60, DAY, 10, 0), [(insta, "rest")])
        self.assertEqual(w.look([insta], now + 1 + BREAK, DAY, 10, 0), [])
        self.assertEqual(w.stopped, 1)

    def test_reels_at_once_or_not_counted(self):
        reel = tab("https://www.instagram.com/reel/a/", front=False)
        self.assertEqual(Watch().look([reel], T0, DAY, 0, 0), [(reel, "reels")])
        self.assertEqual(Watch().look([reel], T0, DAY, None, 0), [])

    def test_too_long_on_a_addictive_site_in_front(self):
        w, yt = Watch(), tab("https://www.youtube.com/watch?v=a")
        for i in range(300):  # 598 seconds
            self.assertEqual(w.look([yt], T0 + 2 * i, DAY, 10, 10), [])
        self.assertEqual(w.look([yt], T0 + 600, DAY, 10, 10), [(yt, "time")])

    def test_behind_doesnt_count_and_time_away_starts_again(self):
        w = Watch()
        for i in range(200):
            w.look([tab("https://www.facebook.com/")], T0 + 2 * i, DAY, 10, 10)
        self.assertGreater(w.seconds, 390)
        behind = [tab("https://www.facebook.com/", front=False), tab("https://docs.python.org", index=2)]
        for i in range(RESET // 2 + 2):
            w.look(behind, T0 + 400 + 2 * i, DAY, 10, 10)
        self.assertEqual(w.seconds, 0)

    def test_a_long_sleep_counts_as_a_few_seconds(self):
        w, yt = Watch(), tab("https://www.youtube.com/")
        w.look([yt], T0, DAY, 10, 10)
        self.assertEqual(w.look([yt], T0 + 3600, DAY, 10, 10), [])
        self.assertLessEqual(w.seconds, 10)

    def test_paused_it_stops_nothing(self):
        w, reel = Watch(), tab("https://www.youtube.com/shorts/a")
        w.pause(15, T0)
        self.assertEqual(w.look([reel], T0 + 60, DAY, 0, 10), [])
        self.assertEqual(w.look([reel], T0 + 15 * 60 + 1, DAY, 0, 10), [(reel, "reels")])

    def test_the_count_starts_again_each_day(self):
        w = Watch()
        w.look([tab("https://www.youtube.com/shorts/a")], T0, DAY, 0, 10)
        w.rest_until = 0
        w.look([tab("https://www.youtube.com/shorts/b")], T0 + 2, "2026-12-10", 0, 10)
        self.assertEqual(w.stopped, 1)


class AgentTests(unittest.TestCase):
    def test_by_default_ten_reels_then_its_calm_page(self):
        clock, computer = [T0], Computer()
        f = focused(computer, clock)
        for i in range(11):
            computer.open = [tab(f"https://www.youtube.com/shorts/{i}")]
            f.watch()
            clock[0] += 3
            if i == 5:
                self.assertEqual((f.status()["reels_seen"], f.status()["reels_limit"], f.status()["visible"]), (6, 10, True))
        (t, url), = computer.replaced
        self.assertTrue(url.startswith("http://127.0.0.1:8045/lipa-speech/agents/focused/tab.html?why=reels&reels=10"), url)
        f.watch()
        self.assertEqual(len(computer.replaced), 1)  # Its own page is left alone

    def test_its_settings(self):
        clock, computer = [T0], Computer([tab("https://www.youtube.com/shorts/a")])
        focused(computer, clock, reels="allow", minutes="off").watch()
        self.assertEqual(computer.replaced, [])
        computer = Computer([tab("https://www.linkedin.com/feed/")])
        f = focused(computer, clock, minutes="5")
        for _ in range(152):
            f.watch()
            clock[0] += 2
        self.assertEqual(len(computer.replaced), 1)
        self.assertIn("why=time", computer.replaced[0][1])

    def test_pause_and_resume_by_voice_and_by_button(self):
        clock, computer = [T0], Computer([tab("https://www.youtube.com/shorts/a")])
        f = focused(computer, clock, reels="0")
        said = asyncio.run(f.handle("Pause focus for 15 minutes"))
        self.assertTrue(said.startswith("Focused is paused for 15 minutes, until "), said)
        f.watch()
        self.assertEqual(computer.replaced, [])
        self.assertTrue(f.status()["visible"] and f.status()["paused_until"])
        self.assertEqual(asyncio.run(f.do(Action("resume"))), "Focused is back on.")
        f.watch()
        self.assertEqual(len(computer.replaced), 1)
        self.assertIsNone(asyncio.run(f.do(Action("pause", "45"))))  # Not one of its choices

    def test_any_number_typed_in_its_settings(self):
        clock = [T0]
        self.assertEqual(focused(Computer(), clock, reels="3", minutes="45").limits(), (3, 45))
        self.assertEqual(focused(Computer(), clock, reels="0", minutes="1").limits(), (0, 1))
        self.assertEqual(focused(Computer(), clock, reels="allow", minutes="off").limits(), (None, 0))
        for reels, minutes in [("-2", "0"), ("ten", "abc"), ("2.5", "1000"), ("", "")]:  # Not a number it can use: the default
            self.assertEqual(focused(Computer(), clock, reels=reels, minutes=minutes).limits(), (10, 10), (reels, minutes))
        f = focused(Computer(), clock)
        f.set_setting("reels", "7")
        self.assertEqual(f.limits(), (7, 10))

    def test_your_own_addictive_sites(self):
        from agents.user.focused.watch import ADDICTIVE, site_of, sites_of
        self.assertEqual(focused(Computer(), [T0]).sites(), ADDICTIVE)  # Its own list
        self.assertEqual(focused(Computer(), [T0], added="reddit.com, youtube.com").sites(), ADDICTIVE + ("reddit.com",))  # Plus yours
        self.assertEqual(focused(Computer(), [T0]).status()["own_sites"], list(ADDICTIVE))  # For its page: these have no remove
        self.assertEqual(sites_of("reddit.com, https://www.X.com/home , not a site,reddit.com"), ("reddit.com", "x.com"))
        for typed, site in [("Reddit.com", "reddit.com"), ("https://m.twitch.tv/videos", "twitch.tv"), ("news.ycombinator.com", "news.ycombinator.com")]:
            self.assertEqual(site_of(typed), site, typed)
        for bad in ["reddit", "", "a b.com", "javascript:alert(1)"]:
            self.assertIsNone(site_of(bad), bad)
        self.assertIsNone(kind_of("https://old.reddit.com/r/all", ("reddit.com",)))  # Not its other subdomains (music.youtube.com)
        self.assertEqual(kind_of("https://old.reddit.com/r/all", ("old.reddit.com",)), "addictive")  # Unless added
        self.assertIsNone(kind_of("https://notreddit.com/", ("reddit.com",)))
        computer, clock = Computer(), [T0]
        f = focused(computer, clock, added="reddit.com", minutes="1")
        computer.open = [Tab("Google Chrome", 1, 1, "https://www.reddit.com/r/all", True), Tab("Google Chrome", 1, 2, "https://mail.google.com/", False)]
        for _ in range(40):
            clock[0] += 2
            f.watch()
        self.assertEqual([t.url for t, _ in computer.replaced], ["https://www.reddit.com/r/all"])  # Yours is stopped; mail isn't

    def test_off_a_mac_it_says_so_and_does_nothing(self):
        f = Focused(computer=None, settings=Memory())
        f.computer = None
        f.watch()
        self.assertIn("Mac", f.status()["problem"])

    def test_switched_off_its_status_says_so(self):
        f = focused(Computer(), [T0])
        f.enabled = lambda: False
        self.assertEqual((f.status()["off"], f.status()["visible"]), (True, False))


class MacTests(unittest.TestCase):
    def run_with(self, answers):
        calls = []

        def run(args, **kw):
            calls.append(args)
            if args[0] == "ps":
                return SimpleNamespace(returncode=0, stdout="Finder\nGoogle Chrome\nGoogle Chrome Helper\nSafari\n", stderr="")
            return answers(args[2])
        return browsers.Mac(run=run), calls

    def test_it_reads_only_open_browsers_and_knows_the_tab_in_front(self):
        def answers(script):
            if 'application "Safari"' in script:
                return SimpleNamespace(returncode=0, stdout="false\n1\t1\ttrue\thttps://www.tiktok.com/\n", stderr="")
            return SimpleNamespace(returncode=0, stdout="true\n1\t1\tfalse\thttps://a.com/\n1\t2\ttrue\thttps://x.com/home\n"
                                                        "2\t1\ttrue\thttps://b.com/\n", stderr="")
        mac, calls = self.run_with(answers)
        tabs = mac.tabs()
        self.assertEqual([(t.browser, t.url, t.front) for t in tabs],
                         [("Safari", "https://www.tiktok.com/", False), ("Google Chrome", "https://a.com/", False),
                          ("Google Chrome", "https://x.com/home", True), ("Google Chrome", "https://b.com/", False)])
        self.assertEqual(len(calls), 3)  # ps, then Safari and Chrome only: Brave, Edge and Arc aren't open

    def test_it_says_when_macos_hasnt_allowed_it(self):
        mac, _ = self.run_with(lambda s: SimpleNamespace(returncode=1, stdout="", stderr="execution error: Not authorized to send Apple events to Google Chrome. (-1743)"))
        self.assertEqual(mac.tabs(), [])
        self.assertIn("Google Chrome", mac.problems)
        self.assertIn("Automation", mac.problems["Google Chrome"])

    def test_it_replaces_only_the_same_page_it_saw(self):
        mac, calls = self.run_with(lambda s: SimpleNamespace(returncode=0, stdout="", stderr=""))
        mac.replace(tab('https://www.tiktok.com/"x', window=2, index=3), "http://127.0.0.1:8045/x")
        script = calls[-1][2]
        self.assertIn("tab 3 of window 2", script)
        self.assertIn('if URL of t is "https://www.tiktok.com/\\"x"', script)

    def test_a_slow_browser_is_skipped(self):
        def run(args, **kw):
            if args[0] == "ps":
                return SimpleNamespace(returncode=0, stdout="Safari\n", stderr="")
            raise subprocess.TimeoutExpired(args, 5)
        self.assertEqual(browsers.Mac(run=run).tabs(), [])


if __name__ == "__main__":
    unittest.main()
