"""Hold F9 to talk and press F10 to stop, in any program.

The keys are only looked at. There is no keyboard hook, so nothing you type is recorded."""
import ctypes
import threading
import time

from .tools.control import KEYS


class Hotkeys(threading.Thread):
    def __init__(self, talk, stop, on_press, on_release, on_stop, is_down=None):
        super().__init__(daemon=True)
        self.talk, self.stop = KEYS[talk.casefold()], KEYS[stop.casefold()]
        self.on_press, self.on_release, self.on_stop = on_press, on_release, on_stop
        self.is_down = is_down or (lambda code: bool(ctypes.windll.user32.GetAsyncKeyState(code) & 0x8000))
        self.held = self.talking = self.stopping = False

    def check(self):
        """One look at the keys."""
        talk, stop = self.is_down(self.talk), self.is_down(self.stop)
        if stop and not self.stopping:
            self.on_stop()
        self.stopping = stop
        if talk and not self.held:
            self.held = True
            if not any(self.is_down(code) for code in (0x10, 0x11, 0x12)):  # not with Shift, Ctrl or Alt
                self.talking = bool(self.on_press())
        elif self.held and not talk:
            self.held = False
            if self.talking:
                self.talking = False
                # The answer can take a while, and F10 must keep working.
                threading.Thread(target=self.on_release, daemon=True).start()

    def run(self):
        while True:
            self.check()
            time.sleep(0.015)
