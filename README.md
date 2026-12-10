# lipa desk

Talk to your [lipa](https://lipa.live) agent in English, from your desktop. The listening and the speaking happen on your
computer; the answers come from your lipa agent. Say "play lo-fi jazz" and it plays on YouTube instead.

```
you speak -> speech to text (here) -> "play ..."?  yes -> YouTube
                                                    no  -> your lipa agent (lipa.live chat) -> text to speech (here) -> you hear the answer
```

Open source under the [GPL-3.0](LICENSE). Free to use with any lipa page. "lipa" and "lipa.live" are trademarks: see
[TRADEMARKS.md](TRADEMARKS.md).

## Why a desktop agent

Most of what we ask a computer every day is small: play a song, tell the time, pause the music, open a page. That shouldn't
need a subscription or a giant model in the cloud. lipa desk is a voice agent that lives on your computer:

- **Small on purpose.** Simple rules and a tiny model (Qwen2.5 0.5B) run on your own machine: instant, private, free.
- **Everyday first.** It does the frequent, simple things itself. Questions for your business still reach your lipa agent.
- **Grows with agents.** Every skill is an agent, and anyone can write one.

The idea: a desktop that does the small things when you ask, with agents anyone can write, so nobody pays for a simple
agent again.

## Agents

- **Built in:** the time, the date and the day, answered on your computer at once ("What time is it?").
- **YouTube** is the first agent: "Play lo-fi jazz", "Pause", "Next".

**Add your own:** a folder in `src/agents/` with a `SKILL.md` (what it can do, in plain words and examples) and a
`tools.py` (one method per tool). See [An agent](#an-agent).

## Download

Latest version: **0.2.3** ([all releases](https://github.com/VoiceSmith/lipa-desk/releases)).

| Computer | Download |
|---|---|
| Mac with Apple Silicon (M1 or newer) | [lipa.live.desktop_0.2.3_aarch64.dmg](https://github.com/VoiceSmith/lipa-desk/releases/download/v0.2.3/lipa.live.desktop_0.2.3_aarch64.dmg), or one line in Terminal ([below](#mac)) |
| Windows 10 or 11 | [lipa.live.desktop_0.2.3_x64-setup.exe](https://github.com/VoiceSmith/lipa-desk/releases/download/v0.2.3/lipa.live.desktop_0.2.3_x64-setup.exe) (or the [.msi](https://github.com/VoiceSmith/lipa-desk/releases/download/v0.2.3/lipa.live.desktop_0.2.3_x64_en-US.msi)) |
| Linux | [lipa.live.desktop_0.2.3_amd64.AppImage](https://github.com/VoiceSmith/lipa-desk/releases/download/v0.2.3/lipa.live.desktop_0.2.3_amd64.AppImage) |

## Install

### Mac

Two ways, the same app.

**Option A: one line in Terminal** (simplest; run it again any time to update):

```bash
curl -fsSL https://raw.githubusercontent.com/VoiceSmith/lipa-desk/main/install.sh | sh
```

It downloads the latest `.dmg`, puts the app in Applications and opens it.

**Option B: the .dmg**
1. Download the [.dmg](https://github.com/VoiceSmith/lipa-desk/releases/download/v0.2.3/lipa.live.desktop_0.2.3_aarch64.dmg),
   open it, and drag the app into **Applications**.
2. The first time, right-click the app in Applications and choose **Open**, then **Open** again. (The app isn't signed by
   Apple yet, so a plain double-click says it can't be checked.) If it still won't open: System Settings → Privacy &
   Security → **Open Anyway**.

Either way, allow the microphone when the app asks.

### Windows

1. Download and run the [setup .exe](https://github.com/VoiceSmith/lipa-desk/releases/download/v0.2.3/lipa.live.desktop_0.2.3_x64-setup.exe).
2. If Windows SmartScreen appears, choose **More info**, then **Run anyway** (not signed yet).

### Linux

- AppImage: `chmod +x lipa.live.desktop_0.2.3_amd64.AppImage`, then run it.

### Update or remove

To update, install the new version over the old one (on a Mac, run the Terminal line again). To remove it, quit it from
the menu bar (tray) and delete the app; its speech models and settings are in `~/.lipa-speech` (delete that folder too).

## Use it

1. Open lipa desk. The first start downloads its speech models (about 0.6 GB, once); after that it starts in
   seconds and works without downloading again.
2. Tap the microphone and talk.

It lives in the menu bar (tray): closing the window keeps it there; Quit stops it.

### Answered on your computer

"What time is it?", "What's the date today?" and "What day is it?" are answered at once, without your agent. Questions
like "What time do you open?" still go to your agent.

### YouTube by voice

| Say | It does |
|---|---|
| "Open YouTube" | opens YouTube |
| "Play Bohemian Rhapsody" | plays the top result |
| "Search YouTube for pasta recipes" / "Find videos about volcanoes" | shows the results |
| "Tell me a kids story" / "Show me how to tie a tie" / "Watch Peppa Pig" | plays it |
| "Video mode" / "Music mode" / "Lyrics mode" | what YouTube plays: anything as asked, video songs, songs with lyrics (also in Music, in the app) |
| "Player mode" / "Browser mode" | play inside the app (controlled by voice; ads muted) or in your browser |
| "Pause", "Stop", "Next", "Louder", "Mute" | controls what plays in the app ("Stop" pauses) |
| "Close", "Close the song", "Close YouTube" | closes the player |

Anything else goes to your agent, so questions like "Are you open on Sunday?" still reach it. In Settings, YouTube by voice
can be off, on (fixed phrasings, instant), or on with a small on-device model (Apple Silicon) that understands more ways
of saying it, like "put some jazz on". It only ever opens YouTube pages; nothing said runs as a program.

## How it's organised

```
src/
  engine/lipa_speech/      the core voice engine (Python): ears, mouth, brain. It knows no agent
    server.py              screens, settings, the lipa page, the voice socket; wires the agents in (main); settings.py
    models.py              downloads a model from models/models.json, once
    basics.py              the time, the date, the day: answered here
    ports.py               the parts every backend fits: Ear, Mouth, Brain, Chat (a connected lipa agent)
    voice/                 ear.py (speech to text), mouth.py (text to speech), turns.py (when you start and stop talking)
    brain/                 understands what you say, taught by the agents' Skills: rules.py (simple rules, the default), qwen.py (the small Qwen model)
    talk/                  chat.py (a connected lipa agent's chat), call.py (one call: ear -> brain -> an agent or the lipa agent -> mouth)
    ui/index.html          the app's screen
  engine/lipa_core/        the agent contract, beside the engine and depending on nothing of it: agent.py (Agent and its
                           defaults), action.py, skill.py (reads SKILL.md, checks every action), web.py (only the agent's
                           listed sites), words.py (plain words; which sentences are questions for the business)
  agents/                  agents: each uses lipa_core only, never the engine, to do one thing by voice
    youtube/               SKILL.md (its tools, examples and only site: taught to the brain, checked by the tests),
                           rules.py (Simple rules' patterns), tools.py (does each tool), player.py (browser or app window)
  app/                     the desktop shell: window, tray, YouTube player window; starts the engine
models/                    models.json: every model, its official source and licence. No model files are kept here
tests/                     the engine's tests
packaging/                 builds the engine as one program for the app
```

### An agent

An agent is a folder in `src/agents/` that subclasses the core contract, `lipa_core.Agent`:

```python
class YouTube(Agent):
    SKILL = Path(__file__).with_name("SKILL.md")   # required: what it can do
    RULES = understand                             # optional: its Simple rules

    async def play(self, target, style=""): ...    # one method per tool in SKILL.md, taking what the tool takes
```

It inherits the rest: hearing a sentence, asking the chosen brain, checking the action against `SKILL.md`, doing it, a web
client that reaches only its listed sites, and defaults it may override (`listen`, `failed`, `status`). It may add methods of
its own. It may not change `handle` or `do`, so every action goes through the same checks. A broken contract (no
`SKILL.md`, a tool without its method, other arguments) stops the engine as it starts, never at someone's command.

`SKILL.md` is the one place its knowledge is written:

- **front matter:** its name, its only sites (`network`), the word starts worth asking Qwen about (`cues`), the tools Qwen may name
- **Tools:** what it can do, with each argument's allowed values, e.g. `control(target: pause|resume|next)`
- **Examples:** a sentence and the tool it means. Qwen is shown them, and the tests check the Simple rules against every one

Questions for the business ("Do you play live music?") never go to Qwen, which takes them for commands: they reach your agent.
`LIPA_EVAL_QWEN=<models folder>` runs the real Qwen brain on hard phrasings in the tests.

The models download on first start into `~/.lipa-speech/models/` (see [models/README.md](models/README.md)), so
neither this repository nor the installers carry them.

## Develop

Engine only, in a browser:

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[mac]'   # '.[cpu]' on Windows, Linux and Intel Macs; add ,smart for the Qwen brain
.venv/bin/lipa-speech                                        # then open http://127.0.0.1:8045
PYTHONPATH=src/engine:src:tests .venv/bin/python -m unittest discover -s tests
```

The desktop app (needs [Rust](https://rustup.rs) and Node 18+):

```bash
python3 packaging/build_sidecar.py     # the engine as one program, for the app
cd src/app && npm install && npx tauri icon icon.png
npx tauri dev                          # or: npx tauri build  (installers in src/app/src-tauri/target/release/bundle)
```

While developing, the app reads its screen from `src/engine/lipa_speech/ui`, so a change there needs only a reload (⌘R).
If an engine is already running on port 8045, the app uses it instead of starting its own.
Tagging `v*` builds installers for all three systems on GitHub Actions (`.github/workflows/build.yml`) into a draft
release; publish it, then update the version and links in [Download](#download).

| Setting (environment) | Default | |
|---|---|---|
| `LIPA_SITE`, `LIPA_SLUG` | from Settings | override the saved lipa site and page |
| `SPEECH_PORT` | `8045` | |
| `SPEECH_VOICE` | from Settings | `female` or `male` |
| `SPEECH_CACHE` | `~/.lipa-speech` | `models/` and `settings.json` |

## Licences

Copyright (C) 2026 lipa.live. lipa desk is free software under the [GNU General Public License v3.0](LICENSE):
you may use, study, share and change it, also commercially, as long as what you share stays under the GPL-3.0 with its
source. The licence covers the code, not the lipa name or logo ([TRADEMARKS.md](TRADEMARKS.md)).

The models and libraries it uses keep their own licences: Whisper (MIT), Kokoro-82M (Apache-2.0), kokoro-onnx (MIT), mlx / mlx-whisper (MIT),
faster-whisper (MIT), Qwen2.5 0.5B (Apache-2.0) and Tauri (MIT/Apache-2.0). Kokoro's pronunciation uses espeak-ng
(GPL-3.0), which the installers include; its source is at https://github.com/espeak-ng/espeak-ng. Every bundled library's
licence ships inside the installer (THIRD-PARTY-NOTICES.txt).
