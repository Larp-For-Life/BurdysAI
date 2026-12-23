"""Mouse, keyboard and button control of other programs.

Buttons are found by name through Windows accessibility, because a small AI cannot aim at pixels.
"""
import ctypes
import functools
import glob
import os
import re
import threading
import time
from pathlib import Path

import psutil
import uiautomation as auto

from ..config import fold
from ..names import closest

user32 = ctypes.windll.user32
HALT = threading.Event()  # set by F10: everything BURDYS is doing stops
user32.SetForegroundWindow.argtypes = user32.BringWindowToTop.argtypes = [ctypes.c_void_p]

# BURDYS must not click its own Allow button, run commands, or touch passwords.
BLOCKED = set("""cmd.exe powershell.exe pwsh.exe windowsterminal.exe openconsole.exe conhost.exe wt.exe regedit.exe
    mmc.exe taskmgr.exe powershell_ise.exe consent.exe credentialuibroker.exe keepass.exe keepassxc.exe 1password.exe
    bitwarden.exe python.exe pythonw.exe python3.11.exe pythonw3.11.exe code.exe zed.exe cursor.exe claude.exe
    chatgpt.exe codex.exe mintty.exe""".split())
BLOCKED_TITLES = {"zabezpeceni windows", "windows security"}
NO_TYPING = {"explorer.exe"}  # its address bar and Run box can start programs
MULTILINE = {"notepad.exe", "winword.exe", "wordpad.exe"}
SAVE_AS_F12 = {"mspaint.exe", "winword.exe", "excel.exe", "powerpnt.exe"}  # other programs use Ctrl+Shift+S
# Asked even when the task is already allowed, because these cannot be undone.
RISKY = ("delete remove uninstall buy pay purchase checkout transfer format reset smaz odstran odinstal koup zapla "
         "objedn prevod").split()
KEYS = {"enter": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B, "space": 0x20, "backspace": 0x08, "delete": 0x2E,
        "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "home": 0x24, "end": 0x23, "pageup": 0x21,
        "pagedown": 0x22, "plus": 0xBB, "minus": 0xBD, "comma": 0xBC, "period": 0xBE, "insert": 0x2D, "ctrl": 0x11, "shift": 0x10, "alt": 0x12, **{f"f{i}": 0x6F + i for i in range(1, 13)}}
EXTENDED = {0x2D, 0x2E, 0x26, 0x28, 0x25, 0x27, 0x24, 0x23, 0x21, 0x22}
EXPLORER_KEYS = {"up", "down", "left", "right", "home", "end", "pageup", "pagedown", "tab", "esc", "escape", "ctrl+c",
                 "ctrl+a", "f5", "alt+left", "alt+right", "alt+up"}
SYSTEM_KEYS = {"ctrl+esc", "ctrl+escape", "ctrl+shift+esc", "ctrl+shift+escape", "alt+tab", "alt+shift+tab", "alt+esc",
               "alt+escape", "f9", "f10"}  # F9 and F10 belong to BURDYS itself
MEDIA = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "volume_up": 0xAF, "volume_down": 0xAE, "mute_sound": 0xAD}

# Accessible names in Czech and English Discord, accents removed.
DISCORD = {"disconnect": {"odpojit", "disconnect"},
           "mic": {"ztlumit", "zrusit ztlumeni", "mute", "unmute"},
           "sound": {"ztlumit zvuk", "zrusit ztlumeni zvuku", "deafen", "undeafen"}}
DISCORD_ACTIONS = {"disconnect": ("disconnect", None), "mute": ("mic", True), "unmute": ("mic", False),
                   "deafen": ("sound", True), "undeafen": ("sound", False)}


def clean_message(text):
    """One line without emoji Discord would turn into menus, mass mentions or slash commands."""
    text = " ".join("".join(c for c in str(text or "") if c.isprintable() and ord(c) < 0x10000 or c == "\n").split())
    text = re.sub(r"@(everyone|here)\b", r"\1", text, flags=re.I).lstrip("/")
    return re.sub(r"(^|\s)[@#:](?=\w)", r"\1", text)[:1800]


class Stopped(Exception):
    pass


class UserStop(Stopped):
    """The user pressed Esc or F10, or took the mouse. This ends the whole task."""


def with_windows(fn):
    """Windows accessibility has to be started separately on every thread."""
    @functools.wraps(fn)
    def run(*args, **kw):
        with auto.UIAutomationInitializerInThread():
            auto.SetGlobalSearchTimeout(2)
            try:
                return fn(*args, **kw)
            except Stopped as e:
                if isinstance(e, UserStop):
                    HALT.set()
                return f"Stopped: {e}"
    return run


def process_name(pid):
    try:
        return psutil.Process(pid).name().casefold()
    except psutil.Error:
        return ""


class Mouse:
    """Moves the real pointer. If the user grabs the mouse or presses Esc, everything stops."""
    GRAB = 90  # pixels; smaller nudges are ignored

    def __init__(self):
        self.at = None
        # The user has usually just clicked Allow, so wait until their hand is still.
        last, still, stop = auto.GetCursorPos(), 0, time.monotonic() + 4
        while still < 4 and time.monotonic() < stop:
            time.sleep(0.07)
            now = auto.GetCursorPos()
            still = still + 1 if now == last else 0
            last = now

    def check(self):
        if HALT.is_set() or user32.GetAsyncKeyState(0x1B) & 0x8000:
            raise UserStop("the user pressed stop.")
        if self.at:
            x, y = auto.GetCursorPos()
            if abs(x - self.at[0]) > self.GRAB or abs(y - self.at[1]) > self.GRAB:
                raise UserStop("the user moved the mouse.")

    def move(self, x, y, pause=0.004):
        self.check()
        self.at = (int(x), int(y))
        user32.SetCursorPos(*self.at)
        time.sleep(pause)

    def glide(self, x, y, step=14, pause=0.004):
        x0, y0 = self.at or auto.GetCursorPos()
        n = max(1, int(max(abs(x - x0), abs(y - y0)) / step))
        for i in range(1, n + 1):
            self.move(x0 + (x - x0) * i / n, y0 + (y - y0) * i / n, pause)

    def button(self, down, right=False):
        code = (8 if down else 16) if right else (2 if down else 4)
        user32.mouse_event(code, 0, 0, 0, 0)
        time.sleep(0.02)

    def click(self, x, y, times=1, right=False):
        self.glide(x, y, 40)
        time.sleep(0.06)  # programs need a moment to notice the pointer before a press
        self.check()
        user32.SetCursorPos(*self.at)  # undo small nudges, so the click lands exactly
        for _ in range(times):
            self.button(True, right)
            self.button(False, right)
        time.sleep(0.12)

    def tap(self, x, y):
        """A quicker click for Paint, where a picture needs more than a hundred of them."""
        self.glide(x, y, 80)
        time.sleep(0.02)
        self.check()
        user32.SetCursorPos(*self.at)
        self.button(True)
        self.button(False)
        time.sleep(0.03)

    def drag(self, points, before=lambda: None):
        self.at = None
        self.move(*points[0], pause=0.02)
        before()
        self.button(True)
        try:
            for p in points[1:]:
                self.glide(*p)
                time.sleep(0.03)
        finally:
            self.button(False)

    def trace(self, points, before=lambda: None):
        """Draw lines from point to point. Paint joins the points itself, but looks at the mouse only about 60 times a second."""
        self.at = None
        self.move(*points[0], pause=0.02)
        before()
        self.button(True)
        try:
            for p in points[1:]:
                self.move(*p, pause=0.035 if len(points) < 12 else 0.02)  # a lost corner shows more than a lost point of a curve
        finally:
            self.button(False)


def press(code, down):
    user32.keybd_event(code, 0, (1 if code in EXTENDED else 0) | (0 if down else 2), 0)


def press_all(*codes):
    """A key or a shortcut: all down, then all up again."""
    try:
        for c in codes:
            press(c, True)
    finally:
        for c in reversed(codes):
            press(c, False)


class BadKeys(ValueError):
    pass


def parse_keys(keys):
    """'ctrl+s' or 'Page_Down' as (name, key codes). Raises BadKeys for keys BURDYS may not press."""
    combo = fold(keys or "").replace(" ", "").replace("_", "").replace("return", "enter").replace("control", "ctrl")
    parts = [p for p in combo.split("+") if p]
    codes = [KEYS.get(p) or (ord(p.upper()) if len(p) == 1 and p.isascii() and p.isalnum() else None) for p in parts]
    if not codes or None in codes or codes[-1] in (0x10, 0x11, 0x12):
        raise BadKeys("Error: use keys like enter, ctrl+s or alt+left. The Windows key is not allowed.")
    if {"ctrl", "alt"} <= set(parts) or "+".join(parts) in SYSTEM_KEYS:
        raise BadKeys("Refused: that system shortcut is not allowed.")
    return "+".join(parts), codes


def identity(w):
    """What counts as one program. Windows Store apps all share one process, so there it is the window."""
    return w.NativeWindowHandle if process_name(w.ProcessId) == "applicationframehost.exe" else w.ProcessId


class Control:
    def __init__(self, config, confirm, launch):
        self.confirm, self.launch = confirm, launch  # a Permission, and a function that opens an app by name
        self.names = list(config.get("names", {}))
        self.approved = config["approved_apps"]
        self.games = {g.casefold() for g in config.get("no_control_while_running", [])}

    # ---- safety -------------------------------------------------------------------------------

    def _game(self):
        for p in psutil.process_iter(["name"]):
            if (p.info["name"] or "").casefold() in self.games:
                return p.info["name"]

    def _blocked(self, pid):
        return pid == os.getpid() or process_name(pid) in BLOCKED

    def _refusal(self):
        game = self._game()
        return game and f"Refused: {game} is running. Controlling the mouse could upset its anti-cheat. Close it first."

    # ---- windows ------------------------------------------------------------------------------

    def _names(self, app):
        names = {fold(app)}
        for name, aliases in self.approved.items():
            group = {fold(name), *map(fold, aliases)}
            if names & group:
                names |= group
        return names

    def _find(self, app):
        names, best = self._names(app), (0, None)
        for w in auto.GetRootControl().GetChildren():
            box = w.BoundingRectangle
            if not (box.width() and box.height()) or self._blocked(w.ProcessId):
                continue
            exe, title = process_name(w.ProcessId).removesuffix(".exe"), fold(w.Name or "")
            if title in BLOCKED_TITLES:
                continue
            score = max(3 if fold(exe) == n else 2 if title.endswith(n) else 1 if len(n) > 3 and n in title else 0
                        for n in names)
            if score > best[0]:
                best = (score, w)
        return best[1]

    def _front(self, w):
        handle = w.NativeWindowHandle
        if user32.IsIconic(handle):
            user32.ShowWindow(handle, 9)
        for _ in range(6):
            if self._is_front(w):
                return
            # Windows only lets a background program change the active window right after a key press.
            press(0x12, True)
            press(0x12, False)
            user32.SetForegroundWindow(handle)
            user32.BringWindowToTop(handle)
            time.sleep(0.25)
        raise Stopped("I could not bring that window to the front.")

    def _is_front(self, w):
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value == w.ProcessId

    def _window(self, app, wait=8):
        stop = time.monotonic() + wait
        while True:
            w = self._find(app)
            if w or time.monotonic() > stop:
                return w
            time.sleep(0.4)

    def _open(self, app):
        """The program's window. Opens the program if it is not running yet."""
        w = self._window(app, 4)
        if not w and self.launch(app).startswith("Opening"):
            w = self._window(app, 12)
            time.sleep(1)  # let it draw itself
        return w

    @staticmethod
    def _controls(w, seconds=6):
        stop = time.monotonic() + seconds
        for c, _ in auto.WalkControl(w, maxDepth=60):
            if time.monotonic() > stop:
                return
            yield c

    CLICKABLE = {"ButtonControl", "SplitButtonControl", "CheckBoxControl", "RadioButtonControl", "MenuItemControl",
                 "TabItemControl", "HyperlinkControl", "ListItemControl", "TreeItemControl", "EditControl",
                 "ComboBoxControl"}

    def _clickable(self, w):
        for c in self._controls(w):
            if c.ControlTypeName in self.CLICKABLE and (c.Name or "").strip():
                box = c.BoundingRectangle
                if box.width() and box.height() and not c.IsOffscreen:
                    yield c

    # ---- tools --------------------------------------------------------------------------------

    @with_windows
    def click(self, app, name, double=False, right=False):
        if self._refusal():
            return self._refusal()
        want = fold(name or "").strip()
        w = self._open(app) if want else None
        if not w:
            return f"Error: no open window for {app}." if want else "Error: which button?"
        found = list(self._clickable(w))
        for test in (lambda n: n == want, lambda n: n.startswith(want), lambda n: want in n):
            hit = next((c for c in found if test(fold(c.Name).strip())), None)
            if hit:
                break
        if not hit:
            return f"Error: nothing called {name} is visible in {app}. Use use_program to find it by sight."
        label = " ".join(hit.Name.split())[:80]
        if not self.confirm(f"Click “{label}” in {app}?", any(r in fold(label) for r in RISKY), identity(w)):
            return "The user said no. Nothing was clicked."
        self._front(w)
        box = hit.BoundingRectangle
        Mouse().click((box.left + box.right) // 2, (box.top + box.bottom) // 2, 2 if double else 1, right)
        return f"Clicked {label} in {app}."

    @with_windows
    def type(self, app, text):
        if self._refusal():
            return self._refusal()
        w = self._open(app) if text else None
        if not w:
            return f"Error: no open window for {app}." if text else "Error: no text to type."
        exe = process_name(w.ProcessId)
        if exe in NO_TYPING:
            return "Refused: typing into File Explorer is not allowed."
        if exe == "discord.exe":
            return "Refused: Discord messages are sent with send_discord_message."
        text = "".join(c for c in str(text)[:3000] if c == "\n" or c.isprintable())
        if exe not in MULTILINE:
            text = text.replace("\n", " ")  # Enter would send a chat message
        if not self.confirm(f"Type this in {app}?\n{text[:400]}", inside=identity(w)):
            return "The user said no. Nothing was typed."
        self._front(w)
        self._write(w, text)
        return f"Typed the text in {app}."

    @with_windows
    def keys(self, app, keys):
        if self._refusal():
            return self._refusal()
        try:
            combo, codes = parse_keys(keys)
        except BadKeys as e:
            return str(e)
        w = self._open(app)
        if not w:
            return f"Error: no open window for {app}."
        if process_name(w.ProcessId) in NO_TYPING and combo not in EXPLORER_KEYS:
            return "Refused: that key is not allowed in File Explorer."
        if process_name(w.ProcessId) == "discord.exe" and codes[-1] == 0x0D:
            return "Refused: Discord messages are sent with send_discord_message."
        if not self.confirm(f"Press {combo} in {app}?", inside=identity(w)):
            return "The user said no. Nothing was pressed."
        self._front(w)
        press_all(*codes)
        return f"Pressed {combo} in {app}."

    # ---- saving as a file ---------------------------------------------------------------------

    @staticmethod
    def _dialogs(w):
        """Standard dialogs that are open in a window."""
        return [c for c in w.GetChildren() if c.ControlTypeName == "WindowControl" and c.ClassName == "#32770"]

    def _part(self, windows, kind, number):
        """A part of a standard dialog. Windows gives them the same number in every language."""
        return next((c for w in windows for c in self._controls(w, 3)
                     if c.ControlTypeName == kind and c.AutomationId == number), None)

    def _fill(self, w, field, text):
        """Type into a field of a dialog. Real keys are needed: Windows shows a text set in another way, but does not use it."""
        for _ in range(3):
            field.SetFocus()
            time.sleep(0.2)
            press_all(0x11, 0x41)
            self._write(w, text)
            time.sleep(0.6)  # a dialog that is still opening may put its own text back
            if field.GetPattern(auto.PatternId.ValuePattern).Value == text:
                return True
        return False

    def _close_dialogs(self, w):
        """Leave every open dialog without saving or replacing anything."""
        for _ in range(4):
            if not self._dialogs(w) or not self._is_front(w):
                return
            press_all(0x1B)
            time.sleep(0.4)

    @with_windows
    def save(self, app, path=None, said=True):
        """Save what is open in a program, as the file path (a Path) or under the name it already has.

        said=False means the user named no file, so the path is only used for something that has no name yet."""
        if self._refusal():
            return self._refusal()
        w = self._window(app, 2)
        if not w:
            return f"Error: no open window for {app}."
        exe = process_name(w.ProcessId)
        if exe in NO_TYPING or exe == "discord.exe":
            return f"Error: nothing can be saved in {app}."

        def files(since=0.0):
            """The file itself, or with the ending the program adds to a name without one."""
            added = [] if re.fullmatch(r"\.[A-Za-z]\w{0,9}", path.suffix) else path.parent.glob(glob.escape(path.name) + ".*")
            return [str(f) for f in (path, *added) if f.is_file() and f.stat().st_mtime >= since]
        first, n = path, 2
        while path and not said and files():  # a suggested name must not replace anything
            path, n = first.with_name(f"{first.stem} ({n}){first.suffix}"), n + 1
        new = path and said
        old = new and files()
        question = f"Replace this file?\n{old[0]}" if old else f"Save this in {app}?\n{path if new else ''}".strip()
        if not self.confirm(question, always=bool(old), inside=identity(w)):
            return "The user said no. Nothing was saved."
        self._front(w)
        start = time.time()
        press_all(*([0x11, 0x53] if not new else [0x7B] if exe in SAVE_AS_F12 else [0x11, 0x10, 0x53]))
        stop, field = time.monotonic() + (6 if new else 2), None
        while not field and time.monotonic() < stop:
            time.sleep(0.3)
            field = self._part(self._dialogs(w), "EditControl", "1001")
        if not field and not new:
            return f"Saved in {app}."
        if not path:
            self._close_dialogs(w)
            return "Error: this is new and has no name yet. Ask the user what to call the file."
        if not field:
            return f"Error: no window for the file name appeared in {app}. Use use_program and look for Save as in its menu."
        filled = self._fill(w, field, str(path))
        if not self._is_front(w):
            raise Stopped("another window came to the front.")
        if not filled:
            self._close_dialogs(w)
            return f"Error: {app} did not take the file name. Nothing was saved."
        press_all(0x0D)
        stop = time.monotonic() + 8
        while time.monotonic() < stop and not HALT.is_set():
            time.sleep(0.3)
            open_ = self._dialogs(w)
            saved = files(start - 2)
            if saved and not open_:
                return f"Saved as {saved[0]}."
            question = [d for o in open_ for d in self._dialogs(o)]
            if not question:
                continue
            text = " ".join(" ".join((c.Name or "").split()) for d in question for c in self._controls(d, 2)
                            if c.ControlTypeName == "TextControl")[:200]
            yes, name = self._part(question, "ButtonControl", "CommandButton_6"), Path(old[0] if old else path)
            # Whole words only: "hrad" is also in "nahradit".
            about_it = re.search(rf"(?<!\w){re.escape(fold(name.stem))}({re.escape(fold(name.suffix))})?(?!\w)", fold(text))
            if not (old and yes and about_it):
                # The user agreed to nothing like this, and it could be about another file. So the answer is no.
                self._close_dialogs(w)
                return f"Error: nothing was saved, because {app} asked: {text or 'a question'}"
            box = yes.BoundingRectangle  # the user already agreed to replace exactly this file
            Mouse().click((box.left + box.right) // 2, (box.top + box.bottom) // 2)
        self._close_dialogs(w)
        return f"Error: {app} did not save the file."

    @with_windows
    def discord(self, action):
        if action not in DISCORD_ACTIONS:
            return f"Error: action must be one of {', '.join(DISCORD_ACTIONS)}."
        if self.confirm.strict and not self.confirm(f"Discord voice: {action}?"):
            return "The user said no. Nothing was changed."
        if not self._window("Discord", 1):
            self.launch("Discord")  # brings it back from the tray
        w = self._window("Discord", 12)
        if not w:
            return "Error: Discord did not open."
        kind, want = DISCORD_ACTIONS[action]
        button, stop = None, time.monotonic() + 4
        while not button and time.monotonic() < stop:
            button = self._discord_button(w, kind)
            if not button:
                time.sleep(0.5)
        if not button:
            return ("Error: the user is not in a Discord voice call, or the button is hidden." if kind == "disconnect"
                    else "Error: I could not find that Discord button.")
        if want is not None:
            toggle = button.GetPattern(auto.PatternId.TogglePattern)
            name = fold(button.Name)
            is_on = bool(toggle.ToggleState) if toggle else name.startswith(("zrusit", "un"))
            if is_on == want:
                return f"Discord: {action} was already set."
        invoke = button.GetPattern(auto.PatternId.InvokePattern)
        if invoke:
            invoke.Invoke()  # presses the button without moving the mouse
        else:
            button.GetPattern(auto.PatternId.TogglePattern).Toggle()
        if kind == "disconnect":
            for _ in range(10):
                time.sleep(0.3)
                if not self._discord_button(w, kind):
                    return "Discord: disconnect done."
            return "Error: I pressed Disconnect, but Discord still shows the call."
        return f"Discord: {action} done."

    def _write(self, w, text):
        for ch in text:
            if HALT.is_set() or user32.GetAsyncKeyState(0x1B) & 0x8000:
                raise UserStop("the user pressed stop.")
            if not self._is_front(w):
                raise Stopped("another window came to the front.")
            if ch == "\n":
                press(0x0D, True)
                press(0x0D, False)
            else:
                auto.SendUnicodeChar(ch)
            time.sleep(0.008)

    # ---- Discord messages ---------------------------------------------------------------------

    def _message_box(self, w):
        """Discord's text field and the chat it belongs to, e.g. (field, 'Petr')."""
        for c in self._controls(w):
            if c.ControlTypeName == "EditControl":
                m = re.match(r"(?:Zpráva(?: uživateli| pro)?|Message)\s+[@#]?(.+)", (c.Name or "").strip())
                if m:
                    return c, m[1].strip()
        return None, ""

    @staticmethod
    def _box_text(box):
        text = box.GetPattern(auto.PatternId.TextPattern)
        value = text.DocumentRange.GetText(-1) if text else box.GetPattern(auto.PatternId.ValuePattern).Value
        value = "".join(c for c in value or "" if c not in "\ufeff\u200b\ufffc\r")
        return " ".join(value.split())

    @with_windows
    def send_discord(self, person, text):
        text = clean_message(text)
        if not text or not (person or "").strip():
            return "Error: both the person and the message are needed. Ask the user."
        person = closest(person, self.names) or person.strip().lstrip("@#")
        if self._refusal():
            return self._refusal()
        # A message always shows who gets it and what it says, unless this exact person was already allowed.
        named = any(closest(word, [person]) for word in re.findall(r"\w+", self.confirm.request))
        if not self.confirm(f"Send this Discord message to {person}?\n“{text}”", always=not named):
            return "The user said no. Nothing was sent."
        if not self._window("Discord", 1):
            self.launch("Discord")
        w = self._window("Discord", 12)
        if not w:
            return "Error: Discord did not open. Nothing was sent."
        self._front(w)
        box, chat = self._message_box(w)
        if fold(chat) != fold(person):
            press_all(0x11, 0x4B)  # Ctrl+K finds a chat
            time.sleep(0.6)
            self._write(w, person)
            time.sleep(1.0)
            press(0x0D, True)
            press(0x0D, False)
            stop = time.monotonic() + 5
            while fold(chat) != fold(person) and time.monotonic() < stop:
                time.sleep(0.4)
                box, chat = self._message_box(w)
        if not box or fold(chat) != fold(person):
            return f"Error: I could not open a chat called {person}" + (f", only {chat}" if chat else "") + ". Nothing was sent."
        if self._placeholder_free(box, chat):
            return f"Error: there is already unfinished text in the chat with {chat}. Nothing was sent."
        box.SetFocus()
        time.sleep(0.2)
        self._write(w, text)
        time.sleep(0.4)
        written = self._box_text(box)
        if written != text:
            return f"Error: Discord shows “{written[:80]}” instead of the message. It was not sent; it is still in the box."
        _, chat = self._message_box(w)
        if fold(chat) != fold(person) or not self._is_front(w):
            raise Stopped("the chat changed before sending.")
        press(0x0D, True)
        press(0x0D, False)
        for _ in range(12):
            time.sleep(0.3)
            box, _ = self._message_box(w)
            if box and not self._placeholder_free(box, chat):
                return f"Sent to {chat}: {text}"
        return "Error: I pressed Enter, but the message is still in the box, so it was probably not sent."

    def _placeholder_free(self, box, chat):
        """Text the user typed. An empty box may report its grey hint, which does not count."""
        text = self._box_text(box)
        return "" if fold(text) == fold(" ".join((box.Name or "").split())) else text

    def _discord_button(self, w, kind):
        for c in self._controls(w):
            if c.ControlTypeName in ("ButtonControl", "CheckBoxControl") and fold(c.Name or "").strip() in DISCORD[kind]:
                return c

    def media(self, action, steps=1):
        if action not in MEDIA:
            return f"Error: action must be one of {', '.join(MEDIA)}."
        try:
            steps = max(1, min(int(steps or 1), 25)) if action.startswith("volume") else 1
        except (TypeError, ValueError):
            steps = 1
        for _ in range(steps * (2 if action.startswith("volume") else 1)):
            user32.keybd_event(MEDIA[action], 0, 1, 0)
            user32.keybd_event(MEDIA[action], 0, 3, 0)
            time.sleep(0.02)
        return f"Media: {action} done."


