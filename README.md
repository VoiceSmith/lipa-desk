<p align="center">
  <img src="docs/assets/banner.png" alt="lipa desk: turn your computer, your voice AI agent" width="100%">
</p>

# lipa desk

**Turn your computer into your voice AI agent.** Free, open source and private, for Mac, Windows and Linux.

<p align="center">
  <a href="https://lipalive.github.io/lipa-desk/"><b>🌐 Project page</b></a> &nbsp;·&nbsp;
  <a href="https://youtube.com/shorts/3DKuSAP3FLI"><b>🎬 Watch the demo</b></a> &nbsp;·&nbsp;
  <a href="#install"><b>⬇ Download</b></a> &nbsp;·&nbsp;
  <a href="#an-agent"><b>🧩 Build your own agent</b></a>
</p>

*Talk to it, and it does everyday things itself, like playing a song, telling a story, writing a tweet, applying for a job
or telling the time or date.* It runs with small models on your own machine.

<p align="center">
  <a href="https://youtube.com/shorts/3DKuSAP3FLI">
    <img src="docs/assets/poster.png" alt="Watch lipa desk play a song, tell the time, write a tweet and open LinkedIn Jobs, by voice" width="300">
  </a>
</p>

## Say it and it's done.

| You say | lipa desk |
|---|---|
| "Can you play Die With A Smile song for me?" | Playing Die With A Smile song, on YouTube |
| "Volume up." | Louder |
| "What time is it?" | It's 11:50 PM |
| "Can you write a tweet about Friday evening?" | Writes a short post and opens X; you check it and press Post |
| "Can you apply for a job?" | Opens LinkedIn Jobs, searched and filtered; you apply |
| "Schedule a task for tomorrow at noon." | Scheduled |

<p align="center">
  <img src="docs/assets/agents.png" alt="The agents in Settings: YouTube, Stay focused, Weather, Write a post on X" width="46%">
  &nbsp;
  <img src="docs/assets/listening.png" alt="Listening: say Lipa off or tap when done" width="46%">
</p>

> **Your agents framework, open source: extend, contribute, share.** Every skill is an agent. Add one, switch one off, or
> write your own. 👉 [How to add your own agent](#an-agent)

## Why a desktop agent

Most of what we ask a computer every day is small: play a song, tell the time, pause the music, open a page. That shouldn't
need a subscription or a giant model in the cloud. lipa desk is a voice agent that lives on your computer:

- **Small on purpose.** Simple rules and a tiny model (Qwen2.5 0.5B or Gemma 3 270M) run on your own machine: instant,
  private, free. On Windows and Linux the models run with llama.cpp (GGUF); on a Mac with Apple's MLX, or GGUF if you choose
  it in Settings › Brain.
- **Everyday first.** It does the frequent, simple things itself.
- **Grows with agents.** Every skill is an agent: add one, switch it off, or write your own.

The idea: a desktop that does the small things when you ask, with agents anyone can write, so nobody pays for a simple
agent again.

How it works: the listening and the speaking happen on your computer, in English, and an agent on your computer does what
you ask ("play lo-fi jazz", "what time is it?").

```
you speak -> speech to text (here) -> an agent here does it (YouTube, Clock, yours...) -> text to speech (here) -> you hear it
```

## Agents

- **System agents** come with lipa desk and are always on: [Clock](src/agents/system/clock/README.md) ("What time is it?").
- **User agents** add the skills you choose:
  - [YouTube](src/agents/user/youtube/README.md): "Play lo-fi jazz", "Pause"
  - [Focused](src/agents/user/focused/README.md): stops reels after ten, and long stays on addictive sites (Mac first)
  - [Weather](src/agents/user/weather/README.md): "Will it rain tomorrow?", "Weather in London" (off until you switch it on)
  - [Find jobs on LinkedIn](src/agents/user/linkedin_jobs/README.md): "Apply for a job" opens LinkedIn Jobs, searched and
    filtered; you apply
  - [Write a post on X](src/agents/user/x_post/README.md): "Write a tweet saying …" opens a new post with a short story
    about it (about 200 letters, written by the model brain; your words as said with Simple rules); you press Post (off
    until you switch it on)
  Switch them on or off, change their settings and preview their card in Settings › Agents.

Everything you say is offered to every agent at once; the one that knows it answers, and the rest goes to your lipa agent.
Each agent runs in its own process, reaches only the sites it lists, and can't take lipa desk down with it.

👉 **How to add your own agent:** a folder in `src/agents/user/` with a `SKILL.md` (what it can do, in plain words and examples), a `tools.py`
(one method per tool) and, if you like, a `ui/` folder with its own card and settings page. See [An agent](#an-agent).

**System agents need extra care.** They can't be switched off and still answer while music plays, so a mistake in one
reaches everyone: build one to answer only plain, whole questions, so a song's words never set it off. Guardrails: only
agents lipa desk ships can be system agents (no agent can make itself one), and like every agent they run in their own
process and reach only the sites they list.

## Install

Always the newest version. Every release, with its notes: [releases page](https://github.com/lipalive/lipa-desk/releases).

### Mac

**[⬇ Download for Mac](https://github.com/lipalive/lipa-desk/releases/latest/download/lipa-desk-mac.dmg)** · Apple Silicon (M1 or newer)

1. Open the `.dmg` and drag the app into **Applications**.
2. Open it. The first time, the app isn't signed by Apple yet, so macOS says *"lipa desk" Not Opened*:
   1. Click **Done** (not Move to Trash).
   2. Open **System Settings → Privacy & Security** and scroll down to *"lipa desk" was blocked*.
   3. Click **Open Anyway**, then confirm.

Or one line in Terminal instead (it downloads the latest `.dmg`, puts the app in Applications and opens it, with no
warning; run it again any time to update):

```bash
curl -fsSL https://raw.githubusercontent.com/lipalive/lipa-desk/main/install.sh | sh
```

Either way, allow the microphone when the app asks.

### Windows

**[⬇ Download for Windows](https://github.com/lipalive/lipa-desk/releases/latest/download/lipa-desk-windows.exe)** · Windows 10 or 11

1. Run the setup `.exe`. If your browser warns about the download, choose **Keep**.
2. The first time, the app isn't signed yet, so a blue *"Windows protected your PC"* box appears:
   1. Click **More info**.
   2. Click **Run anyway**.

### Linux

**[⬇ Download for Linux](https://github.com/lipalive/lipa-desk/releases/latest/download/lipa-desk-linux.AppImage)** · AppImage

Make it runnable (`chmod +x lipa-desk-linux.AppImage`), then run it.

The warnings come only the first time: after that it opens like any other app.

### Update or remove

To update, install the new version over the old one (on a Mac, run the Terminal line again). To remove it, quit it from
the menu bar (tray) and delete the app; its speech models and settings are in `~/.lipa-speech` (delete that folder too).

## Use it

1. Open lipa desk. The first start downloads its speech models (about 0.6 GB, once); after that it starts in
   seconds and works without downloading again.
2. Tap the microphone and talk.

It lives in the menu bar (tray): closing the window keeps it there; Quit stops it.

**Microphone always on** (Settings › Microphone, off by default): from the start it listens for its name, "Lipa" or
one you choose. Until you say it, what it hears is dropped on your computer: not acted on, shown, kept or sent. Say
"Lipa" (or "Lipa, what time is it?") and it answers like a call you tapped; "Lipa off", or two quiet minutes, puts it
back to waiting. The menu bar shows a dot while it listens, and Stop listening there turns the microphone off.

## How it's organised

```
src/
  engine/lipa_speech/   the voice engine (Python): ears (speech to text), mouth (text to speech), brain, the app's screen
  engine/lipa_core/     the agent contract every agent builds on
  agents/system/        system agents, always on (clock)
  agents/user/          user agents, the skills you choose (focused, linkedin_jobs, weather, x_post, youtube): add yours here
  app/                  the desktop shell (Tauri): window, tray, player window; starts the engine
models/                 where each model comes from (models.json); no model files are kept here
tests/                  the tests
packaging/              builds the engine into one program for the app
```

### An agent

An agent is a folder in `src/agents/user/` (or `system/`) that subclasses the core contract, `lipa_core.Agent`:

```python
class YouTube(Agent):
    SKILL = Path(__file__).with_name("SKILL.md")   # required: what it can do
    RULES = understand                             # optional: its Simple rules (claims "sure" when they match)
    SETTINGS = {"plays": ("video", "music", "lyrics")}  # optional: its settings' choices, the default first (or "": free text)

    async def play(self, target, style=""): ...    # one method per tool in SKILL.md, taking what the tool takes
```

It inherits the rest: claiming a sentence from its rules, checking the action against `SKILL.md`, doing it, a web client
that reaches only its listed sites, and defaults it may override (`listen`, `failed`, `status`, `event`, `taken`, `start`,
`watch`). An agent that keeps watch in the background sets `WATCH` (seconds): its `watch()` then runs that often, in its own
process, only while it is on (Focused: the browser's tabs, every two seconds). It may add methods of
its own. It may not change `claim`, `handle` or `do`, so every action goes through the same checks. A broken contract (no
`SKILL.md`, a tool without its method, other arguments) stops the engine as it starts, never at someone's command.

`SKILL.md` is the one place its knowledge is written:

- **front matter:** its name, its own `version` (raise it when the agent changes), its only sites (`network`), the word starts worth asking Qwen about (`cues`), the tools Qwen may
  name (`model`), `starts: off` for a user agent that stays off until you switch it on (Weather), and `questions: yes` for one
  that answers questions (the clock): Qwen is otherwise never asked about a question, which is for your lipa agent
- **Tools:** what it can do, with each argument's allowed values, e.g. `control(target: pause|resume|next)`
- **Examples:** a sentence and the tool it means. Qwen is shown them, and the tests check the Simple rules against every one

Each agent runs in **its own process**, started by lipa desk. They talk by JSON lines on the agent's stdin and stdout
(`lipa_core/protocol.py`), so an agent could one day be written in any language. If an agent crashes, lipa desk carries on
and starts it again; when lipa desk goes, its agents go with it.

Every sentence heard is **broadcast** to every agent that is on. Each answers at once from its own rules, doing nothing yet:
*sure* (its rules know it), *maybe* (only its cue words matched), *no*, or *hold* (YouTube while music plays: the mic is its
own, so the song's words reach nobody, except a system agent sure of a plain question like "What time is it?"). One sure agent does it and the others are told. A tie goes to a system agent; two
user agents sure, and you are asked which ("Weather or YouTube?"): your pick is remembered for that sentence. Only maybes: Qwen is asked **once**, with every maybe agent's tools in one prompt (`youtube.play`, ...), and the
one it names does it. Nobody: your lipa agent answers.

Its screen is its own, in `ui/`, all optional, written in plain HTML and CSS:

- **`widget.html`:** its card on the Talk screen (YouTube: now playing, with ⏮ ⏸ ⏭). Its `status()` says when it shows.
- **`settings.html`:** its page in Settings › Agents. **`preview.json`:** sample states for Preview, to design it without the real thing.
- **`icon.svg`:** its icon in Settings › Agents.
- **`tab.html`:** a page it may open in a browser tab, at lipa desk's own address (Focused: "Reels are off").

lipa desk shows each page in a sandboxed frame that can't go online or read the app. The page talks to the app only through
`lipa.js` (link it as `/lipa-speech/kit/lipa.js`; the app writes it into the page, which may load nothing else): `lipa.status(fn)`, `lipa.do(tool, target)` (checked like a voice command) and `lipa.settings`.
`lipa.css` gives it the app's look, to keep or change.

Questions for the business ("Do you play live music?") never go to Qwen, which takes them for commands: they reach your agent.
`LIPA_EVAL_QWEN=<models folder>` runs the real Qwen brain on hard phrasings in the tests.

The YouTube and Clock agents' icons (not Focused's) are from [Font Awesome Free](https://fontawesome.com) by Fonticons, Inc., under CC BY 4.0. The settings and preview icons are from [Feather](https://feathericons.com), MIT.

The models download on first start into `~/.lipa-speech/models/` (see [models/README.md](models/README.md)), so
neither this repository nor the installers carry them.

## Develop

Engine only, in a browser:

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[mac]'   # '.[cpu]' on Windows, Linux and Intel Macs; add ,smart for the model brain (MLX and GGUF); add --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu (metal on a Mac) for llama.cpp's prebuilt wheels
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
`npx tauri dev` also runs the engine and the agents straight from `src/`, with the Python that `build_sidecar.py` set up
(`.build-venv`): a change to them needs only an app restart, not a new build. `LIPA_PACKED=1 npx tauri dev` runs the packed
engine instead, as the installer has it. Release builds always use the packed engine.
If an engine is already running on port 8045, the app uses it instead of starting its own.
Tagging `v*` builds installers for all three systems on GitHub Actions (`.github/workflows/build.yml`) into a draft
release; publish it, then update the version and links in [Install](#install).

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
faster-whisper (MIT), llama.cpp / llama-cpp-python (MIT), Qwen2.5 0.5B (Apache-2.0), Gemma 3 270M (Gemma Terms of Use)
and Tauri (MIT/Apache-2.0). Kokoro's pronunciation uses espeak-ng
(GPL-3.0), which the installers include; its source is at https://github.com/espeak-ng/espeak-ng. Every bundled library's
licence ships inside the installer (THIRD-PARTY-NOTICES.txt).
