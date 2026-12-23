"""Repairs names that speech recognition gets wrong, using the "names" list in config.json."""
import re
from difflib import SequenceMatcher

from .config import fold


ENDINGS = dict.fromkeys(("ovy", "owy", "owi", "ové", "ove"), "ovi")  # misheard forms of "-ovi"


def alike(a, b):
    return SequenceMatcher(None, fold(a), fold(b)).ratio()


def closest(word, names):
    """The known name meant by a word, also with a Czech ending ('Petrovi'), or None."""
    word = word.strip().lstrip("@")
    for name in names:
        if fold(word) == fold(name) or (len(name) > 3 and fold(word).startswith(fold(name)) and len(word) - len(name) <= 4):
            return name
    score, name = max(((alike(word, n), n) for n in names), default=(0, None))
    return name if score >= 0.78 and len(word) > 3 else None


def repair(text, names, phrases=()):
    for right, wrong in dict(phrases).items():
        for w in sorted(wrong, key=len, reverse=True):
            text = re.sub(rf"\b{re.escape(w)}\b", right, text, flags=re.I)
    for name, misheard in names.items():
        for wrong in sorted([*misheard, name], key=len, reverse=True):
            text = re.sub(rf"\b{re.escape(wrong)}(ovi|ovy|owy|owi|ové|ove|em|u|y)?\b",
                          lambda m: name + ENDINGS.get((m[1] or "").lower(), m[1] or ""), text, flags=re.I)

    def fix(m):
        word = m[0]
        if any(fold(word).startswith(fold(name)) for name in names):
            return word  # already right, perhaps with a Czech ending
        for name in names:
            # Also without a Czech ending: "Dyskordu" is "Discord" + "u".
            for end in ("", *(e for e in ("ovi", "em", "u", "y", "e") if word.endswith(e) and len(word) - len(e) > 4)):
                stem = word.removesuffix(end)
                if len(name) > 4 and abs(len(stem) - len(name)) <= 1 and 0.76 <= alike(stem, name) < 1:
                    return name + end
        return word
    return re.sub(r"[^\W\d_]{5,}", fix, text)
