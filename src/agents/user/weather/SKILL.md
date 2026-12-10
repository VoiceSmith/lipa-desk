---
name: weather
version: 0.2.1
title: Weather
icon: 🌤️
kind: user
description: Says the weather now and tomorrow, for your city or any city.
network: geocoding-api.open-meteo.com, api.open-meteo.com
cues: weather, rain, snow, forecast, temperature
model: now, tomorrow
starts: off
---

# Weather

A user agent. The weather comes from Open-Meteo (free, no account): only the city's name and place go there. Nothing you
said goes anywhere. Your city is set once in its settings page.

## Tools

- `now(target?)`: the weather now and today, in a city (yours when none is named)
- `tomorrow(target?)`: tomorrow's weather, in a city (yours when none is named)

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
- "What's the news?" → none
