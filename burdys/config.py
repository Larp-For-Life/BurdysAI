import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def merge(base, extra):
    """Settings from extra win. Lists of names, apps and voices are combined."""
    out = dict(base)
    for key, value in extra.items():
        out[key] = merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def load(folder=ROOT):
    """config.json, plus your private settings in config.local.json if there are any."""
    config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    private = folder / "config.local.json"
    return merge(config, json.loads(private.read_text(encoding="utf-8"))) if private.exists() else config


def fold(text):
    """Lowercase and strip accents, so 'Příšera' matches 'prisera'."""
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()
