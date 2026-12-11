"""What the person chose on the app's Settings page, kept in ~/.lipa-speech/settings.json."""
import json
import re
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

SLUG = re.compile(r"^[a-z0-9-]{1,64}$")
AGENT = re.compile(r"^[a-z0-9_-]{1,64}$")  # An agent's name: its folder, so a Python name (focused, youtube)
BRAINS = ("rules", "qwen", "gemma", "own")  # Settings' Brain: simple rules, a small model (Qwen, Gemma) or your own, on this computer
MODEL_ID = re.compile(r"^[A-Za-z0-9][\w.-]{0,63}/[\w.-]{1,96}$")  # A Hugging Face model: org/name
STARTS = ("tray", "window", "manual")  # When I log in, in the menu bar / with the window open / only when I open it
OLD_STARTS = {"on": "tray", "off": "manual"}  # Saved by 0.2.5
LISTENS = ("tap", "wake")  # The microphone: only when you tap it / from the start, for sentences that begin with "Lipa"


@dataclass
class Settings:
    site: str = "https://lipa.live"  # Where the lipa page and its chat live
    slug: str = ""                   # The lipa page to talk to (lipa.live/{slug})
    voice: str = "female"            # or "male"
    brain: str = "rules"
    own_model: str = ""               # Your own model for the brain: a Hugging Face model id (mlx-community/...)
    runner: str = "mlx"               # How models run on a Mac: mlx (Apple's, fastest) or gguf (llama.cpp, as on Windows)
    start_at_login: str = "tray"     # The desktop app starts by itself at login: quietly in the menu bar, with its window, or not
    wake_word: str = "Lipa"          # What wakes it while the microphone is always on (and what agents hear as "Lipa")
    listen: str = "tap"              # tap: the mic is on only after you tap it; wake: on from the start, for "Lipa, ..." only
    agent: str = ""                  # The connected page's assistant name, as lipa's dashboard sent it ("" before one connects)
    off: list = field(default_factory=list)  # The agents switched off in Settings › Agents, by name; the rest are on
    agent_settings: dict = field(default_factory=dict)  # Each agent's own settings, {name: {key: value}}, checked by the agent
    picks: dict = field(default_factory=dict)  # Which agent you picked when two were sure, by sentence (crew.Choices)
    seen: list = field(default_factory=list)   # The agents met so far: one that starts off is switched off when first met

    def meet(self, agents: "list[tuple[str, str]]") -> bool:
        """agents: (name, starts on|off). The new ones are remembered, and switched off if they start off; True if any were new."""
        new = [(n, s) for n, s in agents if n not in self.seen]
        self.seen = sorted(set(self.seen) | {n for n, _ in new})
        self.off = sorted(set(self.off) | {n for n, s in new if s == "off"})
        return bool(new)

    # The store agents keep their settings in (lipa_core.Store); saved with the rest by whoever owns the file
    def get(self, agent: str, key: str) -> "str | None":
        return self.agent_settings.get(agent, {}).get(key)

    def set(self, agent: str, key: str, value: str) -> None:
        self.agent_settings.setdefault(agent, {})[key] = value

    def values_of(self, agent: str) -> dict:
        return dict(self.agent_settings.get(agent, {}))

    def update(self, changes: dict) -> None:
        """Checks and applies changes from the Settings page; raises ValueError with words for the person."""
        site = str(changes.get("site", self.site)).strip().rstrip("/")
        slug = str(changes.get("slug", self.slug)).strip().strip("/")
        if "/" in slug:  # A pasted link works too: https://lipa.live/cafe -> the site and cafe
            link, slug = slug.rsplit("/", 1)
            site = link if "://" in link else f"https://{link}"  # lipa.live/cafe: https is meant
        slug = slug.lower()
        agent = str(changes.get("agent", self.agent if slug == self.slug else "")).strip()[:60]  # Another page: its own name
        voice, brain = changes.get("voice", self.voice), changes.get("brain", self.brain)
        off = changes.get("off", self.off)
        commands = changes.get("commands")  # Saved before Settings › Agents: YouTube by voice, off or on
        if commands == "smart":  # Saved before the Brain setting: "understand more ways of saying it" is now the Qwen brain
            brain = "qwen"
        if commands is not None:
            off = [n for n in off if n != "youtube"] + (["youtube"] if commands == "off" else [])
        if not isinstance(off, list) or not all(isinstance(n, str) and AGENT.match(n) for n in off):
            raise ValueError("Agents switched off are a list of agent names")
        if brain not in BRAINS:
            raise ValueError(f"Brain is one of: {', '.join(BRAINS)}")
        own = str(changes.get("own_model", self.own_model)).strip()
        own = re.sub(r"^(?:https?://)?(?:www\.)?huggingface\.co/", "", own).split("?")[0].strip("/")  # A pasted link works too
        own = "/".join(own.split("/")[:2])  # org/name, without /tree/main...
        if "brain" in changes and brain != "own" and "own_model" not in changes:
            own = ""  # Another brain chosen: your own model is forgotten (enter it again to use it)
        if own and not MODEL_ID.match(own):
            raise ValueError("Your own model is a Hugging Face model id, like mlx-community/Qwen2.5-1.5B-Instruct-4bit")
        if brain == "own" and not own:
            raise ValueError("Enter a Hugging Face model first")
        runner = changes.get("runner", self.runner)
        if runner not in ("mlx", "gguf"):
            raise ValueError("Models run with MLX or GGUF")
        start_at_login = changes.get("start_at_login", self.start_at_login)
        start_at_login = OLD_STARTS.get(start_at_login, start_at_login)
        if start_at_login not in STARTS:
            raise ValueError(f"Start is one of: {', '.join(STARTS)}")
        wake = " ".join(str(changes.get("wake_word", self.wake_word)).split())
        if not 2 <= len(wake) <= 20 or not re.match(r"^[^\W\d_]+(?: [^\W\d_]+)?$", wake):  # Letters, any language
            raise ValueError("The wake word is one or two words, letters only, like Lipa or Hey Nova")
        listen = changes.get("listen", self.listen)
        if listen not in LISTENS:
            raise ValueError(f"Listen is one of: {', '.join(LISTENS)}")
        if not re.match(r"^https?://[\w.-]+(:\d+)?$", site):
            raise ValueError("The lipa site should look like https://lipa.live")
        if slug and not SLUG.match(slug):
            raise ValueError("The page name is the part after lipa.live/: letters, numbers and dashes")
        if voice not in ("female", "male"):
            raise ValueError("Voice is female or male")
        self.site, self.slug, self.voice = site, slug, voice
        self.off = sorted(set(off))
        self.brain = brain
        self.own_model = own
        self.runner = runner
        self.agent = agent if slug else ""
        self.start_at_login = start_at_login
        self.listen = listen
        self.wake_word = wake

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2))

    @classmethod
    def load(cls, path: Path, **overrides) -> "Settings":
        known = {f.name for f in fields(cls)}
        try:
            raw = json.loads(path.read_text())
            if raw.get("lyrics") is True and "plays" not in raw:  # Saved before "YouTube plays" had three choices
                raw["plays"] = "lyrics"
            youtube = {k: raw[k] for k in ("plays", "play_in") if isinstance(raw.get(k), str)}  # Saved before agents kept their own
            if youtube:
                raw.setdefault("agent_settings", {}).setdefault("youtube", {}).update(youtube)
            saved = {k: v for k, v in raw.items() if k in known}
        except (OSError, ValueError):
            raw, saved = {}, {}
        if not isinstance(saved.get("picks"), dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in saved["picks"].items()):
            saved.pop("picks", None)
        if not isinstance(saved.get("seen"), list) or not all(isinstance(n, str) and AGENT.match(n) for n in saved["seen"]):
            saved.pop("seen", None)
        if not isinstance(saved.get("agent_settings"), dict) or not all(isinstance(v, dict) for v in saved["agent_settings"].values()):
            saved.pop("agent_settings", None)
        settings = cls(**saved)
        if "commands" in raw:  # Saved before Settings › Agents
            settings.update({"commands": raw["commands"]})
        settings.update({k: v for k, v in overrides.items() if v})
        return settings
