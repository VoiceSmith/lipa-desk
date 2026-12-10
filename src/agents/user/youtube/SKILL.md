---
name: youtube
version: 1.0.0
title: Play songs and videos on YouTube
icon: ▶️
kind: user
description: Plays songs and videos on YouTube, searches it, and controls what is playing, by voice.
network: www.youtube.com
cues: youtube, song, music, play, video, watch, listen, hear, put
model: play, search
---

# YouTube

The YouTube agent. This file is what it teaches the brain; `tools.py` does it, `rules.py` is the Simple rules' fast path.

- `icon`: shown when there is no `ui/icon.svg` (YouTube has one).
- `kind`: user, so it can be switched off in Settings › Agents. System agents are part of lipa desk and always on.
- `network`: the only sites it may reach. lipa desk refuses any other.
- `cues`: Qwen is asked only when a word starting with one of these is said ("listen" counts "listening"), so questions
  for the lipa agent never wait on it.
- `model`: the tools Qwen may name. The rest are understood by the Simple rules only.

## Prompt

You turn a spoken request into one YouTube action, as JSON.

## Tools

- `open()`: open YouTube
- `play(target, style?: lyrics|video)`: play a song, an artist or a video; style only when asked this once
- `search(target)`: show YouTube's results for something
- `control(target: pause|resume|next|previous|replay|close|mute|unmute|louder|quieter)`: the player
- `mode(target: video|music|lyrics|app|browser)`: what YouTube plays, or where it plays

## Examples

Each is taught to Qwen (when its tool is one Qwen may name) and checked by the tests. `(model)`: only Qwen understands it.

- "Open YouTube" → open()
- "Play Bohemian Rhapsody" → play(bohemian rhapsody)
- "Put on Taylor Swift please" → play(taylor swift)
- "Play hello with lyrics" → play(hello, lyrics)
- "Tell me a kids story" → play(kids story, video)
- "Search YouTube for pasta recipes" → search(pasta recipes)
- "Find videos about volcanoes" → search(volcanoes)
- "Put some relaxing jazz on" → play(relaxing jazz) (model)
- "I want to watch something about volcanoes" → play(something about volcanoes, video)
- "I feel like listening to the Beatles" → play(the beatles) (model)
- "Any videos on black holes?" → search(black holes) (model)
- "Pause the music" → control(pause)
- "Skip this song" → control(next)
- "Turn it up" → control(louder)
- "Lyrics mode" → mode(lyrics)
- "Player mode" → mode(app)
- "What time do you close on Sunday?" → none
- "Do you play live music?" → none
- "Let's listen to some old Bollywood songs" → play(old bollywood songs) (model)
- "Pull up videos about the moon landing" → search(moon landing) (model)
