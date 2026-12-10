"""Weather: the weather now and tomorrow, from Open-Meteo (free, no account), said aloud."""
import json
from pathlib import Path
from urllib.parse import urlencode

from lipa_core import Agent

from .rules import understand

PLACES = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
SKIES = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "foggy", 51: "drizzly", 53: "drizzly",
         55: "drizzly", 56: "drizzly", 57: "drizzly", 61: "rainy", 63: "rainy", 65: "pouring", 66: "rainy", 67: "rainy",
         71: "snowy", 73: "snowy", 75: "snowing heavily", 77: "snowy", 80: "showery", 81: "showery", 82: "pouring",
         85: "snowy", 86: "snowy", 95: "stormy", 96: "stormy", 99: "stormy"}
NO_CITY = "Which city? Say “weather in Pune”, or set your city in Settings › Agents › Weather."


class Weather(Agent):
    SKILL = Path(__file__).with_name("SKILL.md")
    RULES = understand
    SETTINGS = {"city": "New York",  # Your city: free text, set in its settings page
                "units": ("celsius", "fahrenheit")}

    # The tools, as SKILL.md lists them

    async def now(self, target: str = "") -> str:
        place, f = await self.forecast(target)
        if not place:
            return f
        now, day = f["current"], f["daily"]
        return (f"In {place} it's {round(now['temperature_2m'])} degrees and {SKIES.get(now['weather_code'], 'mixed')}. "
                f"Today: {round(day['temperature_2m_min'][0])} to {round(day['temperature_2m_max'][0])}, "
                f"{day['precipitation_probability_max'][0] or 0}% chance of rain.")

    async def tomorrow(self, target: str = "") -> str:
        place, f = await self.forecast(target)
        if not place:
            return f
        day = f["daily"]
        return (f"Tomorrow in {place}: {SKIES.get(day['weather_code'][1], 'mixed')}, "
                f"{round(day['temperature_2m_min'][1])} to {round(day['temperature_2m_max'][1])} degrees, "
                f"{day['precipitation_probability_max'][1] or 0}% chance of rain.")

    # Its own

    async def forecast(self, city: str) -> "tuple[str, dict | str]":
        """(the place's name, its forecast), or ("", what to say instead)."""
        city = (city or self.setting("city")).strip()
        if not city:
            return "", NO_CITY
        found = json.loads(await self.web.text(f"{PLACES}?{urlencode({'name': city, 'count': 1, 'language': 'en'})}"))
        if not found.get("results"):
            return "", f"I couldn't find a city called {city}."
        p = found["results"][0]
        query = {"latitude": p["latitude"], "longitude": p["longitude"], "timezone": "auto", "forecast_days": 2,
                 "current": "temperature_2m,weather_code",
                 "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
                 "temperature_unit": self.setting("units")}
        return p["name"], json.loads(await self.web.text(f"{FORECAST}?{urlencode(query)}"))

    def failed(self, action) -> str:
        return "Sorry, I couldn't get the weather right now."


SKILLS = Weather.skills
