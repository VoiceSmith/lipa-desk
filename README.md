# lipa.live desktop

Talk to your [lipa](https://lipa.live) agent in English, from your desktop. Whisper hears you and Kokoro speaks, both on your
computer; the answers come from your lipa agent. Say "play lo-fi jazz" and it plays on YouTube instead.

```
you speak -> Whisper (here) -> "play ..."?  yes -> YouTube
                                            no  -> your lipa agent (lipa.live chat) -> Kokoro (here) -> you hear the answer
```

Free for personal and noncommercial use, with any lipa page. The source is public to read; changing it, sharing copies
and commercial use are not allowed ([PolyForm Strict 1.0.0](LICENSE)). For anything else, contact [lipa.live](https://lipa.live).

## Use it

1. Install lipa.live desktop (Mac, Windows or Linux) from the Releases page, and open it.
2. The first start downloads Whisper and Kokoro (about 0.6 GB, once).
3. Tap the microphone and talk.

It lives in the menu bar (tray): closing the window keeps it there; Quit stops it.

The installers aren't signed yet. On a Mac, the first time, right-click the app and choose Open. On Windows, choose
More info, then Run anyway.

## YouTube by voice

| Say | It does |
|---|---|
| "Open YouTube" | opens YouTube |
| "Play Bohemian Rhapsody" | plays the top result |
| "Search YouTube for pasta recipes" / "Find videos about volcanoes" | shows the results |
| "Tell me a kids story" / "Show me how to tie a tie" / "Watch Peppa Pig" | plays it |
| "Video mode" / "Music mode" / "Lyrics mode" | what YouTube plays: anything as asked, video songs, songs with lyrics (also in Music, in the app) |
| "Player mode" / "Browser mode" | play inside the app (pause, next, mute by voice; ads muted) or in your browser |
| "Pause", "Next", "Louder", "Mute" | controls what plays in the app |

Anything else goes to your agent, so questions like "Are you open on Sunday?" still reach it. In Settings, YouTube by voice
can be off, on (fixed phrasings, instant), or on with a tiny model (Qwen2.5 0.5B, Apple Silicon) that understands more ways
of saying it, like "put some jazz on". It only ever opens YouTube pages; nothing said runs as a program.

## How it's organised

```
src/
  engine/lipa_speech/      the voice engine (Python)
    server.py              screens, settings, the lipa page, the voice socket; settings.py, ports.py
    models.py              downloads a model from models/models.json, once
    voice/                 ear.py (Whisper), mouth.py (Kokoro), turns.py (when you start and stop talking)
    agent/                 brain.py (your lipa agent's chat), call.py (one call: ear -> YouTube or agent -> mouth)
    youtube/               commands.py (the rules and the players), smart.py (the optional tiny model)
    ui/index.html          the app's screen
  app/                     the desktop shell (Tauri): window, tray, YouTube player window; starts the engine
models/                    models.json: every model, its official source and licence. No model files are kept here
tests/                     the engine's tests
packaging/                 builds the engine as one program for the app
```

The models download on first start into `~/.lipa-speech/models/` (see [models/README.md](models/README.md)), so
neither this repository nor the installers carry them.

## Develop

Engine only, in a browser:

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[mac]'   # '.[cpu]' on Windows, Linux and Intel Macs; add ,smart for the tiny model
.venv/bin/lipa-speech                                        # then open http://127.0.0.1:8045
PYTHONPATH=src/engine:tests .venv/bin/python -m unittest discover -s tests
```

The desktop app (needs [Rust](https://rustup.rs) and Node 18+):

```bash
sh packaging/build_sidecar.sh          # the engine as one program, for the app
cd src/app && npm install && npx tauri icon icon.png
npx tauri dev                          # or: npx tauri build  (installers in src/app/src-tauri/target/release/bundle)
```

While developing, the app reads its screen from `src/engine/lipa_speech/ui`, so a change there needs only a reload (⌘R).
If an engine is already running on port 8045, the app uses it instead of starting its own.
Tagging `v*` builds installers for all three systems on GitHub Actions (`.github/workflows/build.yml`).

| Setting (environment) | Default | |
|---|---|---|
| `LIPA_SITE`, `LIPA_SLUG` | from Settings | override the saved lipa site and page |
| `SPEECH_PORT` | `8045` | |
| `SPEECH_VOICE` | from Settings | `female` or `male` |
| `SPEECH_CACHE` | `~/.lipa-speech` | `models/` and `settings.json` |

## Licences

lipa.live desktop is under the [PolyForm Strict License 1.0.0](LICENSE): use it for any noncommercial purpose; no
changes, no redistribution, no commercial use. The models and libraries it uses keep their own licences: Whisper (MIT), Kokoro-82M (Apache-2.0), kokoro-onnx (MIT), mlx / mlx-whisper (MIT),
faster-whisper (MIT), Qwen2.5 0.5B (Apache-2.0) and Tauri (MIT/Apache-2.0). Kokoro's pronunciation uses espeak-ng
(GPL-3.0), which the installers include; its source is at https://github.com/espeak-ng/espeak-ng.
