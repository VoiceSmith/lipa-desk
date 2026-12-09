"""The models: what each is and where it comes from is in models/models.json (bundled into the app); this downloads one, once,
into the models folder (~/.lipa-speech/models/<name>) and says where it is. Nothing here is kept in the code."""
import json
import urllib.request
from pathlib import Path

# models.json: next to this file in the built app, at the repository's top level while developing
_HERE = Path(__file__).resolve().parent
MANIFEST = next((p for p in (_HERE / "models.json", _HERE.parents[2] / "models" / "models.json") if p.exists()), None)


def manifest() -> dict:
    if MANIFEST is None:
        raise RuntimeError("models.json is missing")
    return json.loads(MANIFEST.read_text())


def fetch(name: str, folder: Path) -> Path:
    """The model's folder, downloading it the first time from its source in models.json."""
    spec, target = manifest()[name], folder / name
    if (target / ".complete").exists():
        return target
    target.mkdir(parents=True, exist_ok=True)
    if "huggingface" in spec:
        from huggingface_hub import snapshot_download  # Comes with mlx-whisper, faster-whisper and mlx-lm
        snapshot_download(spec["huggingface"], local_dir=str(target))
    for file, url in spec.get("files", {}).items():
        if not (target / file).exists():
            part = target / f"{file}.part"
            urllib.request.urlretrieve(url, part)
            part.rename(target / file)
    (target / ".complete").touch()
    return target


def described(name: str, folder: "Path | None") -> dict:
    """One model for the Settings page: what it is, where it comes from, and whether it is on this computer yet."""
    spec = manifest().get(name, {})
    return {"id": name, "name": spec.get("name", name), "what": spec.get("what", ""), "license": spec.get("license", ""),
            "official": spec.get("official", ""), "size_mb": spec.get("size_mb"), "default": True,
            "downloaded": bool(folder and (folder / name / ".complete").exists())}
