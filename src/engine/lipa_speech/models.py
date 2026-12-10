"""The models: what each is and where it comes from is in models/models.json (bundled into the app); this downloads one, once,
into the models folder (~/.lipa-speech/models/<name>) and says where it is. Nothing here is kept in the code."""
import json
import shutil
import urllib.request
from pathlib import Path

# models.json: next to this file in the built app, at the repository's top level while developing
_HERE = Path(__file__).resolve().parent
MANIFEST = next((p for p in (_HERE / "models.json", _HERE.parents[2] / "models" / "models.json") if p.exists()), None)


def manifest() -> dict:
    if MANIFEST is None:
        raise RuntimeError("models.json is missing")
    return json.loads(MANIFEST.read_text())


def ready(target: Path, source: str) -> bool:
    """Is the model in target already, from this source? Its .complete marker names the source it came from. Another source
    (models.json changed it in a new version): the old copy is removed, so it downloads again, in the same place.
    An empty marker (made before markers named their source) counts as this source."""
    done = target / ".complete"
    if done.exists():
        had = done.read_text(encoding="utf-8").strip()
        if had in ("", source):
            if not had:
                done.write_text(source, encoding="utf-8")
            return True
        shutil.rmtree(target, ignore_errors=True)
    return False


def source_of(spec: dict) -> str:
    return spec.get("huggingface") or json.dumps(spec.get("files", {}), sort_keys=True)


def fetch(name: str, folder: Path) -> Path:
    """The model's folder: the copy already here, or downloaded once from its source in models.json."""
    spec, target = manifest()[name], folder / name
    if ready(target, source_of(spec)):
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
    (target / ".complete").write_text(source_of(spec), encoding="utf-8")
    return target


def fetch_gguf(name: str, folder: Path) -> Path:
    """The model's GGUF file for llama.cpp (models.json: gguf): the copy already here, or downloaded once."""
    spec, target = manifest()[name]["gguf"], folder / f"{name}-gguf"
    path, source = target / spec["file"], f"{spec['huggingface']}/{spec['file']}"
    if not ready(target, source):
        from huggingface_hub import hf_hub_download
        hf_hub_download(spec["huggingface"], spec["file"], local_dir=str(target))
        (target / ".complete").write_text(source, encoding="utf-8")
    return path


def known(repo: str, gguf: bool = False) -> "str | None":
    """Which of models.json's models a Hugging Face repository is (its MLX one, or its gguf one), so your own model reuses
    the copy already here instead of downloading it again."""
    for name, spec in manifest().items():
        if isinstance(spec, dict) and (spec.get("gguf", {}).get("huggingface") if gguf else spec.get("huggingface")) == repo:
            return name
    return None


def described(name: str, folder: "Path | None", runner: str = "mlx") -> dict:
    """One model for the Settings page: what it is, where it comes from, and whether it is on this computer yet.
    runner: gguf for its llama.cpp file, which has its own size and folder."""
    spec = manifest().get(name, {})
    gguf = runner == "gguf" and "gguf" in spec
    where = f"{name}-gguf" if gguf else name
    return {"id": name, "name": spec.get("name", name), "what": spec.get("what", ""), "license": spec.get("license", ""),
            "official": spec.get("official", ""), "size_mb": spec["gguf"]["size_mb"] if gguf else spec.get("size_mb"),
            "default": True, "downloaded": bool(folder and (folder / where / ".complete").exists())}
