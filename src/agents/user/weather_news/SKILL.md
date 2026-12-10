---
name: weather_news
version: 0.1.0
title: Weather and news
icon: 🌤️
kind: user
description: Says the weather now and tomorrow, for your city or any city, and reads the top headlines from BBC News.
network: geocoding-api.open-meteo.com, api.open-meteo.com, feeds.bbci.co.uk
cues: weather, rain, snow, forecast, temperature, news, headline
model: now, tomorrow, headlines
---

# Weather and news

A user agent. The weather comes from Open-Meteo (free, no account): only the city's name and place go there. The news is
BBC News's public headline feeds, titles only. Nothing you said goes anywhere. Your city is set once in its settings page.

## Tools

- `now(target?)`: the weather now and today, in a city (yours when none is named)
- `tomorrow(target?)`: tomorrow's weather, in a city (yours when none is named)
- `headlines(target?: top|world|india|uk|us|business|technology|science|sport)`: the top headlines (your edition when none is named)

## Examples

Checked by the tests against its Simple rules.

- "What's the weather?" → now()
- "What's the weather like today?" → now()
- "Weather in Pune" → now(pune)
- "What's the weather like in New York?" → now(new york)
- "How hot is it outside?" → now()
- "Is it going to rain today?" → now()
- "What's the weather tomorrow?" → tomorrow()
- "Will it rain tomorrow in London?" → tomorrow(london)
- "Weather forecast for tomorrow" → tomorrow()
- "Watch the weather today" → now()
- "Whats the weather in Paris" → now(paris)
- "What the temperature outside" → now()
- "What's the weather like at your cafe?" → none
- "Do you deliver when it rains?" → none
- "What's the news?" → headlines()
- "What's the latest news" → headlines()
- "Read me the headlines" → headlines()
- "Today's news" → headlines()
- "Tech news" → headlines(technology)
- "What's the business news today?" → headlines(business)
- "News from India" → headlines(india)
- "World news" → headlines(world)
- "Sports news" → headlines(sport)
- "Whats the news today" → headlines()
- "Give me the latest from the BBC" → headlines() (model)
- "Any news about my order?" → none
- "Is there news on the new menu?" → none
