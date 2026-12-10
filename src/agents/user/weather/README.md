# Weather

Says the weather, now and tomorrow. A user agent.

- "What's the weather?", "Is it going to rain today?", "Will it rain tomorrow in London?", "Weather in Pune" (any city).

In **Settings › Agents › Weather**: your city (New York until you change it), and °C or °F.

It reaches only [Open-Meteo](https://open-meteo.com) (`network` in `SKILL.md`), free and with no account. Only the city's
name (to find it) and its place (for the forecast) go there. Nothing you said goes anywhere.

Files: `SKILL.md` its tools and examples · `rules.py` the voice rules · `tools.py` asks Open-Meteo · `ui/` its settings
page and icon.
