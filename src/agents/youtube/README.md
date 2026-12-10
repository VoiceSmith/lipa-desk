# YouTube agent

Plays songs and videos on YouTube by voice.

| Say | It does |
|---|---|
| "Open YouTube" | opens YouTube |
| "Play Bohemian Rhapsody" | plays the top result |
| "Search YouTube for pasta recipes" / "Find videos about volcanoes" | shows the results |
| "Tell me a kids story" / "Show me how to tie a tie" / "Watch Peppa Pig" | plays it |
| "Video mode" / "Music mode" / "Lyrics mode" | what YouTube plays: anything as asked, video songs, songs with lyrics |
| "Player mode" / "Browser mode" | play inside the app (controlled by voice; ads muted) or in your browser |
| "Pause", "Stop", "Next", "Louder", "Mute" | controls what plays in the app ("Stop" pauses) |
| "Close", "Close the song", "Close YouTube" | closes the player |

Anything else goes to your lipa agent, so questions like "Are you open on Sunday?" still reach it. With the Qwen brain
(Apple Silicon) it understands more ways of saying it, like "put some jazz on". It only ever opens YouTube pages; nothing
said runs as a program.

Files: `SKILL.md` (its tools and examples), `rules.py`, `tools.py`, `player.py`.
