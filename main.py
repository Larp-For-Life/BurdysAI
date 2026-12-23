import ctypes
import json
import os
import queue
import sys
import threading
import time
import winsound
from pathlib import Path

import ollama
import psutil
import webview

from burdys.brain import Brain
from burdys.config import ROOT, load
from burdys.db import DB
from burdys.hotkeys import Hotkeys
from burdys.names import repair
from burdys.permission import Permission
from burdys.tools.control import HALT, Control
from burdys.tools.knowledge import Knowledge
from burdys.tools.pc import PC
from burdys.tools.screen import Screen
from burdys.tools.tasks import Tasks
from burdys.voice import Ears, Mouth, sentences
from burdys.wake import Wake

VERSION = "5"
user32 = ctypes.WinDLL("user32")
user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, *[ctypes.c_int] * 4, ctypes.c_uint]
user32.GetForegroundWindow.restype = ctypes.c_void_p
user32.ShowWindow.argtypes, user32.IsIconic.argtypes = [ctypes.c_void_p, ctypes.c_int], [ctypes.c_void_p]


def close_older_copies():
    """Starting BURDYS again replaces the window that is already open, so updates always take effect."""
    mine, old = {os.getpid(), os.getppid()}, []
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info["name"] or "").lower().startswith("python") and p.pid not in mine \
                    and any(os.path.basename(a) == "main.py" for a in p.cmdline()[1:]) and Path(p.cwd()) == ROOT:
                p.terminate()
                old.append(p)
        except psutil.Error:
            pass
    psutil.wait_procs(old, timeout=5)


class Api:
    """Functions the interface can call. Names starting with _ stay hidden from it."""

    def __init__(self, config, db):
        self._cfg, self._window = config, None
        self._news = queue.Queue()
        threading.Thread(target=self._show_news, daemon=True).start()
        self._tasks = Tasks(db)
        self._db = db
        self._knowledge = Knowledge(db, ROOT / "knowledge")
        allowed = Permission(self._confirm)
        self._pc = PC(config, allowed)
        self._control = Control(config, allowed, self._pc.open_app)
        self._brain = Brain(config, db, self._pc, self._tasks, self._knowledge, self._control, Screen(self._control))
        self._language = self._setting("language", "auto")
        self._ears = Ears(config)
        self._mouth = Mouth(config, lambda on: self._emit("speaking", on), lambda e: self._emit("error", e))
        self._voice_on, self._asleep, self._dropped = True, False, False
        self._busy = threading.Lock()
        self._answered, self._allowed, self._question = threading.Event(), False, 0
        self._answered.set()
        self._keys = Hotkeys(config.get("talk_key", "f9"), config.get("stop_key", "f10"),
                             self._talk_key, self.listen_done, self.stop)
        self._wake_word = Wake(config, self._ears.transcribe, self._deaf, self._called, self._command)
        self._wake_word.trouble = lambda why: (self._emit("error", why), self._emit("wake", False))
        self._game, self._game_checked = False, 0

    def _setting(self, name, default):
        rows = self._db.rows("SELECT value FROM settings WHERE name=?", (name,))
        return rows[0]["value"] if rows else default

    def _emit(self, event, data=None):
        """Tell the window something. It is shown in the background, so a busy window never holds up BURDYS."""
        # JSON is valid JavaScript, so text can never break out into code.
        self._news.put(f"burdys({json.dumps(event)}, {json.dumps(data)})")

    def _show_news(self):
        while True:
            script = self._news.get()
            try:
                if self._window:
                    self._window.evaluate_js(script)
            except Exception as e:
                print("The window did not take this:", script[:200], e, file=sys.stderr)

    # ---- permission ----------------------------------------------------------------------------

    def _confirm(self, question):
        self._question += 1
        self._answered.clear()
        self._allowed = False
        self._emit("confirm", {"id": self._question, "text": question})
        hidden, in_front = self._show_above(True)
        if self._voice_on and not in_front:
            self._mouth.say("Potřebuju tvoje svolení." if self._brain.lang == "cs" else "I need your permission.",
                            self._brain.lang)
        if HALT.is_set():
            self._answered.set()
        self._answered.wait(120)
        self._answered.set()
        self._emit("confirm_done")
        self._show_above(False, hidden)
        return self._allowed

    def _show_above(self, on, hide=False):
        """Keep BURDYS above other windows while it asks, without taking the keyboard from the program in use.

        Returns (it was minimised, it was already in front)."""
        try:
            handle = self._window.native.Handle.ToInt64()
        except Exception:  # the question is still shown inside the window
            return False, True
        was_hidden, in_front = bool(user32.IsIconic(handle)), user32.GetForegroundWindow() == handle
        if on and was_hidden:
            user32.ShowWindow(handle, 4)  # show without activating
        user32.SetWindowPos(handle, -1 if on else -2, 0, 0, 0, 0, 0x13)  # keeps place and size, does not activate
        if hide and not on:
            user32.ShowWindow(handle, 7)  # back to the taskbar
        return was_hidden, in_front

    def confirm(self, question_id, allowed):
        if question_id == self._question:
            self._allowed = allowed is True
            self._answered.set()

    # ---- answering -----------------------------------------------------------------------------

    def _friendly(self, e):
        if isinstance(e, ollama.ResponseError) and e.status_code == 404:
            return f"The AI model is missing. Run: ollama pull {self._cfg['model']}"
        if isinstance(e, ConnectionError) or "connect" in str(e).lower():
            return "I can't reach Ollama, the local AI. Start the Ollama app and try again."
        return str(e) or type(e).__name__

    def _answer(self, text):
        lang = None if self._language == "auto" else self._language
        pending = ""

        def on_text(piece):
            nonlocal pending
            self._emit("text", piece)
            ready, pending = sentences(pending + piece)
            if self._voice_on:
                for s in ready:
                    self._mouth.say(s, self._brain.lang)

        def on_tool(name, args, result):
            self._emit("tool", {"name": name, "result": result[:300]})
            with open(ROOT / "data" / "actions.log", "a", encoding="utf-8") as log:
                print(time.strftime("%d.%m. %H:%M"), name, args, "->", result[:200].replace("\n", " / "), file=log)
            if name in ("add_item", "complete_item"):
                self._emit("items", self._tasks.items())

        self._emit("thinking", True)
        try:
            answer = self._brain.ask(text, on_text, on_tool, lang)
            if self._voice_on and pending.strip() and not HALT.is_set():
                self._mouth.say(pending, self._brain.lang)
            self._emit("answer", answer)
            return answer
        except Exception as e:
            self._emit("error", self._friendly(e))
        finally:
            self._emit("thinking", False)

    def state(self):
        failed = self._knowledge.sync()
        return {"company": f"{self._cfg['company']} · version {VERSION}", "brain": self._cfg["model"],
                "voice": self._voice_on, "language": self._language, "wake": self._setting("wake", "off") == "on",
                "keys": [self._cfg.get("talk_key", "f9").upper(), self._cfg.get("stop_key", "f10").upper()],
                "messages": self._db.history(self._brain.chat, 40), "items": self._tasks.items(),
                "files": [r["name"] for r in self._db.rows("SELECT name FROM files ORDER BY name")],
                "failed": failed}

    def send(self, text):
        text = (text or "").strip()[:4000]
        if not text or not self._busy.acquire(blocking=False):
            return False
        try:
            self._asleep = False
            self._mouth.stop()
            self._answer(text)
        finally:
            self._busy.release()
        return True

    # ---- listening -----------------------------------------------------------------------------

    def listen(self):
        if self._busy.locked():
            return False
        self._asleep = self._dropped = False
        self._mouth.stop()
        try:
            self._ears.start()
            threading.Thread(target=self._get_ready, daemon=True).start()
            return True
        except Exception as e:
            self._emit("error", f"Microphone: {e}")
            return False

    def _get_ready(self):
        """Load what was put away, while the user is still speaking."""
        try:
            self._ears.load()
            self._brain.wake_if_asleep()
        except Exception as e:  # the request itself will report the problem
            print("Not ready:", e, file=sys.stderr)

    def listen_done(self):
        if self._dropped:  # stopped with the stop key while recording
            self._dropped = False
            return
        if not self._busy.acquire(blocking=False):
            self._ears.cancel()
            return
        try:
            self._understand(self._ears.finish)
        finally:
            self._busy.release()

    def _understand(self, sound, after_name=None):
        """Turn a recording into text and answer it. after_name: what followed the wake word, if that is known."""
        HALT.clear()
        self._emit("listening", False)
        self._emit("hearing", True)
        try:
            text = after_name or self._ears.transcribe(*sound())
            text = repair(text, self._cfg.get("names", {}), self._cfg.get("phrases", {}))
        except Exception as e:
            self._emit("error", f"Speech recognition: {e}")
            return None
        finally:
            self._emit("hearing", False)
        if HALT.is_set():
            return None
        if not text:
            self._emit("error", "I didn't hear anything. Keep holding while you speak.")
            return None
        if not any(c.isascii() and c.isalpha() for c in text):  # another alphabet means it misheard
            self._emit("error", "I didn't catch that. Please say it again, a little longer.")
            return None
        self._emit("heard", text)
        return self._answer(text)

    def _talk_key(self):
        if self._busy.locked():
            self._emit("notice", "Still working. Press the stop key first if you want something else.")
            return False
        self._emit("listening", "wait")
        ready = self.listen()
        self._emit("listening", ready)
        if ready:
            winsound.Beep(1200, 60)  # the window may be hidden, so say "speak now" with a sound
        return ready

    def stop(self):
        """The stop key: ends speech, the current task and any open question."""
        HALT.set()
        self._mouth.stop()
        if self._ears.recording and not self._busy.locked():
            self._dropped = True
            self._ears.cancel()
            self._emit("listening", False)
        if not self._answered.is_set():
            self._allowed = False
            self._answered.set()
        if self._busy.locked():
            self._emit("notice", "Stopping…")

    # ---- wake word -----------------------------------------------------------------------------

    def _deaf(self):
        """When the wake word must ignore the microphone."""
        if time.monotonic() - self._game_checked > 10:
            self._game, self._game_checked = bool(self._control._game()), time.monotonic()
        return self._busy.locked() or self._ears.recording or self._mouth.speaking or self._asleep or self._game

    def _called(self):
        winsound.Beep(900, 70)
        winsound.Beep(1300, 70)
        threading.Thread(target=self._get_ready, daemon=True).start()
        self._emit("notice", "Yes? I'm listening.")

    def _command(self, piece, after_name):
        def work():
            if not self._busy.acquire(blocking=False):
                return
            try:
                answer = self._understand(lambda: (piece, 16000), after_name)
                if answer and answer.rstrip().endswith("?"):  # BURDYS asked something, so the next words are the reply
                    self._wake_word.expect()
            finally:
                self._busy.release()
        threading.Thread(target=work, daemon=True).start()

    def set_wake(self, on):
        self._db.run("INSERT OR REPLACE INTO settings VALUES('wake', ?)", ("on" if on else "off",))
        (self._wake_word.on.set if on else self._wake_word.on.clear)()

    # ---- buttons -------------------------------------------------------------------------------

    def stop_speaking(self):
        self._mouth.stop()

    def set_voice(self, on):
        self._voice_on = bool(on)
        if not on:
            self._mouth.stop()

    def set_language(self, lang):
        if lang in ("auto", "cs", "en"):
            self._language = lang
            self._db.run("INSERT OR REPLACE INTO settings VALUES('language', ?)", (lang,))

    def complete(self, item_id):
        self._tasks.complete(item_id)
        return self._tasks.items()

    def new_chat(self):
        if self._busy.locked():
            return False
        self._brain.new_chat()
        return True

    def sleep(self):
        if self._busy.locked():
            return False
        self._asleep = True
        self._mouth.stop()
        self._ears.unload()
        try:
            self._brain.sleep()
        except Exception as e:
            self._emit("error", self._friendly(e))
            return False
        return True

    # ---- background work -----------------------------------------------------------------------

    def _start(self):
        with self._busy:
            self._emit("waking", True)
            try:
                self._ears.load()
                self._brain.wake()
                self._emit("waking", False)
            except Exception as e:
                self._emit("waking", False)
                self._emit("error", self._friendly(e))
        self._wake_word.start()
        self._keys.start()
        if self._setting("wake", "off") == "on":
            self._wake_word.on.set()

    def _remind(self):
        while True:
            try:
                for r in self._tasks.take_due():
                    self._emit("reminder", r)
                    self._emit("items", self._tasks.items())
                    self._toast(r)
            except Exception as e:
                print("Reminder problem:", e, file=sys.stderr)
            time.sleep(10)

    def _toast(self, item):
        from xml.sax.saxutils import escape

        from winotify import Notification
        # winotify builds a PowerShell script, so keep characters with a meaning there out of it.
        clean = "".join(c for c in item["title"] if c.isalnum() or c in " .,!?:-()/")[:150]
        Notification(app_id="BURDYS", title="BURDYS", msg=escape(clean) or "Reminder").show()


def main():
    (ROOT / "data").mkdir(exist_ok=True)
    if sys.stderr is None:  # started without a console by start.bat
        sys.stdout = sys.stderr = open(ROOT / "data" / "burdys.log", "a", encoding="utf-8", buffering=1)
    close_older_copies()
    api = Api(load(), DB(str(ROOT / "data" / "burdys.db")))
    window = webview.create_window("BURDYS", str(ROOT / "ui" / "index.html"), js_api=api,
                                   width=1120, height=760, min_size=(720, 560), background_color="#070b12")

    def ready():
        api._window = window
        for job in (api._start, api._remind):
            threading.Thread(target=job, daemon=True).start()

    window.events.loaded += ready
    webview.start()


if __name__ == "__main__":
    main()
