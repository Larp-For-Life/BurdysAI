"""How well does BURDYS hear you? Counts the wrong words in 14 sentences.

    python tests/check_hearing.py           read the sentences aloud (first time), then check
    python tests/check_hearing.py --again   record them again
    python tests/check_hearing.py --robot   quick check with BURDYS's own voices instead of yours

Recordings and the result stay in data/voice-test on this PC. Words that are often misheard can be added to "phrases" or
"names" in config.local.json."""
import re
import sys
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
from burdys.brain import NOT_PEOPLE
from burdys.config import ROOT, fold, load
from burdys.names import repair
from burdys.voice import RATE, Ears, Mouth, resample
from burdys.wake import called

cfg = load()
friend = next((n for n in cfg["names"] if n not in NOT_PEOPLE), "Petr")
LINES = [("cs", f"Napiš {friend}ovi na Discord, že dorazím později."),
         ("cs", "Odpoj mě z Discordu."),
         ("cs", "Otevři Malování a nakresli dům s modrou střechou."),
         ("cs", "Připomeň mi zítra ráno zavolat do tiskárny."),
         ("cs", "Kolik stojí vstup na náš příští larp?"),
         ("cs", "Přeskoč písničku a trochu ji ztlum."),
         ("cs", "Hej Burdysi, kolik je hodin?"),
         ("en", f"Write to {friend} on Discord that I will be late."),
         ("en", "Disconnect me from the Discord call."),
         ("en", "Open Paint and draw a castle with a red flag."),
         ("en", "Remind me tomorrow morning to call the printer."),
         ("en", "Are metal weapons allowed at our events?"),
         ("en", "Open Notepad and write a short shopping list."),
         ("en", "Hey Burdys, what day is it today?")]
FOLDER = ROOT / "data" / "voice-test"


def words(text):
    return re.findall(r"\w+", fold(text))


def mistakes(said, heard):
    """How many words are wrong, missing or extra. Accents and capitals are ignored."""
    a, b = words(said), words(heard)
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


def save(path, audio, rate):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())


def read(path):
    with wave.open(str(path), "rb") as f:
        return np.frombuffer(f.readframes(f.getnframes()), "<i2").astype("float32") / 32767, f.getframerate()


def record(ears, again):
    """Record what is still missing. Returns [(language, sentence, sound, rate)]."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    missing = [i for i in range(len(LINES)) if again or not (FOLDER / f"{i + 1:02}.wav").exists()]
    if missing:
        print("Read each sentence the way you would talk to BURDYS.\n"
              "Press Enter, read it aloud, then press Enter again.\n")
    for i in missing:
        while True:
            input(f"{i + 1}/{len(LINES)}  {LINES[i][1]}\n      Press Enter and read it... ")
            ears.start()
            input("      Recording. Press Enter when you are done. ")
            audio, rate = ears.finish()
            if len(audio):
                save(FOLDER / f"{i + 1:02}.wav", audio, rate)
                print()
                break
            print("      I heard nothing. Once more, please.\n")
    return [(*LINES[i], *read(FOLDER / f"{i + 1:02}.wav")) for i in range(len(LINES))]


def robot():
    """The same sentences from BURDYS's own voices, quieter and with some noise."""
    mouth, noise, clips = Mouth(cfg), np.random.default_rng(1), []
    for lang, text in LINES:
        audio, rate = mouth.render(text, lang)
        audio = resample(audio, rate) * 0.2
        clips.append((lang, text, (audio + noise.normal(0, 0.003, len(audio))).astype("float32"), RATE))
    return clips


def main():
    ears, lines = Ears(cfg), []
    clips = robot() if "--robot" in sys.argv else record(ears, "--again" in sys.argv)

    def say(text=""):
        print(text)
        lines.append(text)
    ears.load()  # so that loading is not part of the time
    wrong, count, took = {"cs": 0, "en": 0}, {"cs": 0, "en": 0}, 0
    for lang, text, audio, rate in clips:
        start = time.time()
        raw = ears.transcribe(audio, rate)
        took += time.time() - start
        heard = repair(raw, cfg["names"], cfg["phrases"])
        bad = mistakes(text, heard)
        wrong[lang] += bad
        count[lang] += len(words(text))
        say(f"{bad} wrong | {text}\n        | {heard}" + (f"\n        | before the repair: {raw}" if raw != heard else ""))
        if "burdys" in fold(text):
            say(f"        | wake word {'recognised' if called(raw, cfg['wake_names']) is not None else 'MISSED'}")
    say(f"\nCzech {wrong['cs']} of {count['cs']} words wrong, English {wrong['en']} of {count['en']}, "
        f"{took / len(clips):.1f} s per sentence")
    if "--robot" not in sys.argv:
        (FOLDER / "result.txt").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
