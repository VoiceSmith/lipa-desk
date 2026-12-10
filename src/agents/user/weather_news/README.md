# Weather and news

Says the weather and reads the headlines. A user agent.

- **Weather:** "What's the weather?", "Is it going to rain today?", "Will it rain tomorrow in London?", "Weather in Pune"
  (any city).
- **News:** "What's the news?", "Read me the headlines", "Tech news", "Business news", "News from India".

In **Settings › Agents › Weather and news**: your city (New York until you change it), °C or °F, which news when you don't name one (top stories, world,
India, UK, US) and how many headlines (3, 5 or 10). The last headlines it read are listed there too.

It reaches only three sites (`network` in `SKILL.md`):
- [Open-Meteo](https://open-meteo.com), free and with no account, for the weather. Only the city's name (to find it) and
  its place (for the forecast) go there.
- BBC News's public RSS feeds (`feeds.bbci.co.uk`), titles only. BBC News is a trademark of the BBC; this agent isn't made
  by or linked to the BBC.

Nothing you said goes anywhere.

Files: `SKILL.md` its tools and examples · `rules.py` the voice rules · `tools.py` asks the sites · `ui/` its settings
page and icon.
