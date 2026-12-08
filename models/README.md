# Models

No model is kept in this repository. [`models.json`](models.json) lists each one the app uses, where it comes from (the
official page and the exact download), and its licence. On first start the app downloads what this computer needs into
`~/.lipa-speech/models/<name>/` (`SPEECH_CACHE` moves it), once; after that it starts from there, offline.

| Name | Used for | Licence |
|---|---|---|
| `whisper-mac` | hearing, on Apple Silicon Macs | MIT |
| `whisper-cpu` | hearing, on Windows, Linux and Intel Macs | MIT |
| `kokoro` | speaking | Apache-2.0 |
| `qwen` | optional: YouTube phrasings the rules miss (Apple Silicon) | Apache-2.0 |

To use another model, change its entry here; the code reads this file (`src/engine/lipa_speech/models.py`).
