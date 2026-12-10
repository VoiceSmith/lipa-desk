import asyncio
import json
import re
import unittest
from pathlib import Path

from agents.user.weather_news import WeatherNews as Weather
from agents.user.weather_news.tools import titles_of
from lipa_core import Action, Memory

AGENTS = Path(__file__).parent.parent / "src" / "agents" / "user"


def examples_hold(test, cls):
    for said, want in re.findall(r'^- "(.+)" → (.+)$', (AGENTS / "weather_news" / "SKILL.md").read_text(), re.M):
        got = cls.skills.rules(said)
        if want == "none":
            test.assertIsNone(got, said)
        else:
            kind, _, target = want.rstrip(")").partition("(")
            test.assertEqual(got, Action(kind, target), said)


def faked(agent, pages):
    """Its web, answering from pages ({url start: text}); every address still checked against its sites."""
    asked = []

    async def text(url, timeout=5):
        agent.web.check(url)
        asked.append(url)
        return next(v for k, v in pages.items() if url.startswith(k))
    agent.web.text = text
    return asked


PLACE = json.dumps({"results": [{"name": "Pune", "latitude": 18.52, "longitude": 73.86}]})
FORECAST = json.dumps({"current": {"temperature_2m": 24.4, "weather_code": 2},
                       "daily": {"temperature_2m_min": [18.2, 17.6], "temperature_2m_max": [29.1, 30.4],
                                 "precipitation_probability_max": [10, 60], "weather_code": [2, 61]}})
WEATHER = {"https://geocoding-api.open-meteo.com/": PLACE, "https://api.open-meteo.com/": FORECAST}


class WeatherTests(unittest.TestCase):
    def test_the_examples_in_its_skill_md(self):
        examples_hold(self, Weather)

    def test_now_and_tomorrow_for_your_city(self):
        w = Weather(settings=Memory({"weather_news": {"city": "Pune"}}))
        asked = faked(w, WEATHER)
        self.assertEqual(asyncio.run(w.handle("What's the weather?")),
                         "In Pune it's 24 degrees and partly cloudy. Today: 18 to 29, 10% chance of rain.")
        self.assertEqual(asyncio.run(w.handle("Will it rain tomorrow?")),
                         "Tomorrow in Pune: rainy, 18 to 30 degrees, 60% chance of rain.")
        self.assertIn("name=Pune", asked[0])
        self.assertIn("temperature_unit=celsius", asked[1])

    def test_a_city_named_and_none_set(self):
        w = Weather(settings=Memory())
        asked = faked(w, WEATHER)
        self.assertIn("Which city?", asyncio.run(w.handle("What's the weather?")))
        self.assertEqual(asked, [])
        asyncio.run(w.handle("Weather in Pune"))
        self.assertIn("name=pune", asked[0])

    def test_a_city_it_cant_find(self):
        w = Weather(settings=Memory())
        faked(w, {"https://geocoding-api.open-meteo.com/": '{"results": []}'})
        self.assertEqual(asyncio.run(w.handle("Weather in Atlantis")), "I couldn't find a city called atlantis.")

    def test_its_city_is_free_text_one_short_line(self):
        w = Weather(settings=Memory())
        w.set_setting("city", "São Paulo")
        self.assertEqual(w.setting("city"), "São Paulo")
        for bad in ["x" * 61, "Pune\nrm -rf"]:
            with self.assertRaises(ValueError):
                w.set_setting("city", bad)
        with self.assertRaises(ValueError):
            w.set_setting("units", "kelvin")

    def test_a_site_that_fails(self):
        w = Weather(settings=Memory({"weather_news": {"city": "Pune"}}))

        async def down(url, timeout=5):
            raise OSError("no internet")
        w.web.text = down
        self.assertEqual(asyncio.run(w.handle("What's the weather?")), "Sorry, I couldn't get the weather right now.")

    def test_only_its_sites(self):
        self.assertEqual(sorted(Weather.skills.network), ["api.open-meteo.com", "feeds.bbci.co.uk", "geocoding-api.open-meteo.com"])
        with self.assertRaises(PermissionError):
            Weather(settings=Memory()).web.check("https://example.com/")


FEED = """<?xml version="1.0"?><rss><channel><title>BBC</title>
<item><title>First story</title></item><item><title>Second story.</title></item><item><title> Third story </title></item>
<item><title>Fourth</title></item></channel></rss>"""


class NewsTests(unittest.TestCase):
    def test_the_examples_in_its_skill_md(self):
        examples_hold(self, Weather)

    def test_the_headlines_of_your_edition_and_a_topic(self):
        n = Weather(settings=Memory({"weather_news": {"count": "3"}}))
        asked = faked(n, {"https://feeds.bbci.co.uk/": FEED})
        self.assertEqual(asyncio.run(n.handle("What's the news?")),
                         "The top headlines from BBC News. First story. Second story. Third story.")
        self.assertEqual(asked[-1], "https://feeds.bbci.co.uk/news/rss.xml")
        asyncio.run(n.handle("Tech news"))
        self.assertEqual(asked[-1], "https://feeds.bbci.co.uk/news/technology/rss.xml")
        self.assertEqual(n.status()["last"], ["First story", "Second story.", "Third story"])

    def test_a_broken_feed(self):
        self.assertEqual(titles_of("<html>not a feed"), [])
        n = Weather(settings=Memory())
        faked(n, {"https://feeds.bbci.co.uk/": "nope"})
        self.assertEqual(asyncio.run(n.handle("What's the news?")), "I couldn't find any headlines right now.")

        async def down(url, timeout=5):
            raise OSError("no internet")
        n.web.text = down
        self.assertEqual(asyncio.run(n.handle("Tech news")), "Sorry, I couldn't get the news right now.")


if __name__ == "__main__":
    unittest.main()
