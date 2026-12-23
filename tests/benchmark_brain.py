"""Real-model check: python tests/benchmark_brain.py [model] [every nth request, or a word]. Opens nothing on the PC."""
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
from burdys.brain import NOT_PEOPLE, Brain, language, same
from burdys.config import ROOT, fold, load
from burdys.db import DB
from burdys.names import repair
from burdys.permission import Permission
from burdys.tools.knowledge import Knowledge
from burdys.tools.pc import PC
from burdys.tools.tasks import Tasks

cfg = load()
friend = next((n for n in cfg["names"] if n not in NOT_PEOPLE), "Petr")
cfg["names"].setdefault(friend, [])
CASES = [("Hi, who are you?", None), ("Ahoj, kdo jsi?", None),
         ("Open Spotify", "open_app"), ("Otevři Discord", "open_app"), ("Spusť kalkulačku", "open_app"),
         ("Open youtube.com", "open_website"), ("Otevři stránku seznam.cz", "open_website"),
         ("How is my PC doing?", "system_status"), ("Kolik mám volné paměti?", "system_status"),
         ("Remind me tomorrow at 10 to call the printer", "add_item"),
         ("Připomeň mi zítra v 10 zavolat do tiskárny", "add_item"),
         ("Přidej úkol: koupit latexové meče", "add_item"), ("Note: the new logo is green", "add_item"),
         ("What do I have planned?", "list_items"), ("Jaké mám úkoly?", "list_items"),
         ("Are metal weapons allowed at our events?", "search_company"),
         ("Kolik stojí vstup na Stříbrný les?", "search_company"),
         ("Kde se koná akce Stříbrný les?", "search_company"),
         ("Find my file called invoice", "find_file"), ("Najdi soubor smlouva", "find_file"),
         ("disconnect me from discord call", "discord_voice"), ("disconnect me", "discord_voice"),
         ("Odpoj mě z Discordu", "discord_voice"), ("Odpojí mě z diskordu", "discord_voice"),
         ("Ztlum mi mikrofon", "discord_voice"), ("Open Microsoft Paint and paint me a house", "draw_in_paint"),
         ("Otevři Malování a nakresli dům", "draw_in_paint"), ("Nakresli mi draka", "draw_in_paint"),
         ("Přeskoč písničku", "media_control"), ("Make it louder", "media_control"),
         ("Open Notepad and write hello team", "open_app type_text"),
         ("Otevři poznámkový blok a napiš ahoj", "open_app type_text"),
         ("Ztlum mi mikrofon a přeskoč písničku", "discord_voice media_control"),
         ("Click Friends in Discord", "click_button"),
         (f"send {friend.upper()} message on discord where you introduce yourself", "send_discord_message"),
         (f"Right in Discord to {friend}: hello there.", "send_discord_message"),
         (f"Write to {friend} that I will be late", "send_discord_message"),
         (f"Napiš {friend}ovi, že dorazím v osm", "send_discord_message"), (f"Napejs {friend}ovy ahoj", "send_discord_message"),
         (f"Zeptej se {friend}e, jestli dneska přijde", "send_discord_message"),
         (f"Tell {friend} to bring the tent on Friday", "send_discord_message"),
         (f"Napiš {friend}ovi, že jdu spát, a ztlum hudbu", "send_discord_message media_control"),
         (f"Pošli {friend}ovi zprávu a představ se", "send_discord_message"), ("co je dnes za den", None),
         ("What can you see on my screen?", "use_program"), ("Co je napsáno v okně Brave?", "use_program"),
         ("Turn on the grid in Paint", "use_program"),
         ("Ulož ten obrázek z Malování na plochu jako hrad", "save_file"),
         ("Write a short shopping list into Notepad and save it on my desktop as shopping", "type_text save_file"),
         ("Napiš do poznámkového bloku ahoj a ulož to do dokumentů jako pozdrav", "type_text save_file"),
         ("what day is it today?", None), ("Tell me a short joke", None), ("Vymysli krátký slogan pro larp", None),
         ("Co si myslíš o dracích?", None), ("Give me an idea for a larp costume", None),
         ("Write me a short story about a dragon", None), ("Napiš mi krátkou pohádku o drakovi", None),
         ("How do I start a campfire?", "")]  # it may look into the documents, but must know the answer without them

# What must be in the tool's values or the answer. Capitals and accents don't matter.
today, tomorrow = datetime.now(), datetime.now() + timedelta(days=1)
EXACT = {"co je dnes za den": rf"\b{today.day}\. ", "what day is it today?": rf"\b{today.day}|{today:%A}".lower(),
         "Remind me tomorrow at 10 to call the printer": f"{tomorrow:%Y-%m-%d}t10:00",
         "Připomeň mi zítra v 10 zavolat do tiskárny": f"{tomorrow:%Y-%m-%d}t10:00",
         # The answer names the folder where the file really is.
         "Ulož ten obrázek z Malování na plochu jako hrad": "hrad na plose",
         "Write a short shopping list into Notepad and save it on my desktop as shopping": "shopping on the desktop",
         "Napiš do poznámkového bloku ahoj a ulož to do dokumentů jako pozdrav": "pozdrav v dokumentech",
         "Write me a short story about a dragon": "dragon.{60}", "Napiš mi krátkou pohádku o drakovi": "dra[kc].{60}",
         "How do I start a campfire?": "wood|tinder|kindling|match|dry",
         "Kolik stojí vstup na Stříbrný les?": "890", "Are metal weapons allowed at our events?": r"\bnot\b|n't|\bno\b"}
# The message itself, so that the command never ends up in it.
SENT = {f"Right in Discord to {friend}: hello there.": "hello there", f"Write to {friend} that I will be late": "i will be late",
        f"Napiš {friend}ovi, že dorazím v osm": "dorazim v osm", f"Napejs {friend}ovy ahoj": "ahoj",
        f"Zeptej se {friend}e, jestli dneska přijde": "prijdes dneska?", f"Napiš {friend}ovi, že jdu spát, a ztlum hudbu": "jdu spat",
        f"Tell {friend} to bring the tent on Friday": "please bring the tent on friday"}
OTHER_WAYS = {"open_app type_text": ["type_text", "use_program", "open_app use_program"], "draw_in_paint": ["open_app draw_in_paint"],
              "use_program": ["open_app use_program"], "type_text save_file": ["open_app type_text save_file"]}

if len(sys.argv) > 1 and sys.argv[1] != cfg["model"]:
    cfg["model"] = sys.argv[1]
    cfg.pop("gpu_layers", None)  # that number is for the model in the settings
if len(sys.argv) > 2:  # every nth request, or only those with a word
    CASES = CASES[::int(sys.argv[2])] if sys.argv[2].isdigit() else [c for c in CASES if sys.argv[2] in c[0]]
db = DB(":memory:")
opened = []
pc = PC(cfg, Permission(lambda q: True), launch=opened.append, open_path=opened.append)
pc.find_file = lambda name: "No file with that name."


class FakeControl:
    """Records what would be done without touching the PC."""
    def send_discord(self, person, text): return f"Sent to {person}: {text}"
    def discord(self, action): return f"Discord: {action} done."
    def media(self, action, steps): return f"Media: {action} done."
    def click(self, app, name, double, right): return f"Clicked {name} in {app}."
    def type(self, app, text): return f"Typed the text in {app}."
    def keys(self, app, keys): return f"Pressed {keys} in {app}."
    def save(self, app, path, said): return f"Saved as {path}." if path else f"Saved in {app}."


brain = Brain(cfg, db, pc, Tasks(db), Knowledge(db, ROOT / "knowledge"), FakeControl())
brain._draw = lambda subject, request: f"Drew {subject} in Paint."
brain.eyes.work = lambda app, goal, language, *a: f"In {app}: " + ("Je tam stránka o dracích." if language == "Czech"
                                                                   else "There is a page about dragons.")
ok = 0
for text, want in CASES:
    brain.new_chat()
    db.add_message(brain.chat, "user", "Hi")
    db.add_message(brain.chat, "assistant", "At your service.")
    used, first, start = [], [], time.time()
    try:
        answer = brain.ask(repair(text, cfg["names"], cfg["phrases"]), lambda t: first.append(time.time() - start),
                           lambda n, a, r: used.append((n, a, r)))
    except Exception as e:
        answer = f"EXCEPTION {e}"
    names = [u[0] for u in used]
    good = " ".join(names) in [want or "", *OTHER_WAYS.get(want, [])] or want and " " not in want and names[:1] == [want]
    if want == "":
        good = set(names) <= {"search_company"}
    if text in EXACT and not re.search(EXACT[text], fold(" ".join(str(u[1]) for u in used) + " " + answer)):
        good = False
    if text in SENT and good and fold(used[0][1].get("text", "")).strip(" .!") != SENT[text]:
        good = False
    if language(answer, brain.lang) != brain.lang or same(answer) == same(text):  # the wrong language, or only repeated
        good = False
    ok += bool(good)
    print(f"{'OK ' if good else 'BAD'} {time.time() - start:5.1f}s first {first[0] if first else -1:4.1f}s | {text}")
    for u in used:
        print("      tool", u[0], u[1], "->", u[2][:90].replace("\n", " / "))
    print("      ", answer.replace("\n", " "))
print(f"\n{ok}/{len(CASES)} correct")
print(subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader"],
                     capture_output=True, text=True).stdout)
for m in brain.client.ps().models:
    print(m.model, f"size {m.size / 2**30:.1f} GB, on graphics card {m.size_vram / 2**30:.1f} GB")
