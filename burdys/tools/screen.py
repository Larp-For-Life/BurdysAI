"""The names and pictures of one program's window, and mouse and keyboard steps inside it.

Rules that do not depend on the AI: pictures contain only that program, clicks and typing reach only that program,
passwords are refused, and steps that cannot be undone are asked every time."""
import ctypes
import re
import struct
import time
import zlib
from collections import namedtuple
from ctypes import wintypes

import numpy as np
import uiautomation as auto

from ..config import fold
from .control import (HALT, MULTILINE, NO_TYPING, BadKeys, Mouse, Stopped, UserStop, identity, parse_keys, press,
                      press_all, process_name)

# Own copies of the Windows libraries, so the types set here do not affect other modules.
user32, gdi32, dwm = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("dwmapi")
P, I, U = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
EACH = ctypes.WINFUNCTYPE(ctypes.c_bool, P, P)
for lib, name, result, args in (
        (user32, "GetDC", P, [P]), (user32, "ReleaseDC", I, [P, P]), (user32, "WindowFromPoint", P, [wintypes.POINT]),
        (user32, "GetAncestor", P, [P, U]), (user32, "GetForegroundWindow", P, []), (user32, "GetLastActivePopup", P, [P]),
        (user32, "SetForegroundWindow", I, [P]), (user32, "GetWindowThreadProcessId", U, [P, P]), (user32, "IsWindow", I, [P]),
        (user32, "IsWindowVisible", I, [P]), (user32, "IsWindowEnabled", I, [P]), (user32, "IsIconic", I, [P]), (user32, "GetWindowRect", I, [P, P]), (user32, "GetClassNameW", I, [P, P, I]),
        (user32, "GetWindowLongW", I, [P, I]), (user32, "EnumWindows", I, [EACH, P]), (user32, "GetSystemMetrics", I, [I]),
        (user32, "GetCursorPos", I, [P]), (user32, "GetAsyncKeyState", ctypes.c_short, [I]),
        (user32, "mouse_event", None, [U, I, I, I, P]),
        (gdi32, "CreateCompatibleDC", P, [P]), (gdi32, "CreateCompatibleBitmap", P, [P, I, I]), (gdi32, "SelectObject", P, [P, P]),
        (gdi32, "DeleteDC", I, [P]), (gdi32, "DeleteObject", I, [P]), (gdi32, "SetStretchBltMode", I, [P, I]),
        (gdi32, "StretchBlt", I, [P, I, I, I, I, P, I, I, I, I, U]), (gdi32, "GetDIBits", I, [P, P, U, U, P, P, U]),
        (dwm, "DwmGetWindowAttribute", I, [P, U, P, U])):
    function = getattr(lib, name)
    function.restype, function.argtypes = result, args

WIDTH, HEIGHT = 1280, 960  # largest picture; bigger ones are slower
CELL = 12  # pixels; how finely other programs are painted over
MENUS = {"#32768", "ComboLBox"}
DESKTOP = {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW"}
# "My main screen", "aktivní okno": no program is named, so the window in front is meant.
ANY = set("""screen window monitor display desktop the my main current active front in on this open
    obrazovka obrazovku obrazovce okno okne plocha plose monitoru aplikace moje hlavni aktivni aktualni toto na""".split())
# Clicking something with one of these words is always asked, whatever was allowed before.
ASK = re.compile(
    r"\b(send|submit|post\b|publish|share|reply|delete|remove|discard|don.?t save|uninstall|install|run\b|download|buy\b|pay\b|"
    r"purchase|checkout|order\b|transfer|reset|replace|overwrite|sign out|log out|odesl|poslat|posli|publik|zverejn|sdilet|"
    r"odpoved|smaz|odstran|zahod|neuklad|odinst|nainst|instal|spust|stahn|koup|zapla|objedn|prevod|nahrad|prepsat|odhlas)"
    r"|\.(exe|msi|bat|cmd|ps1)\b")
PLAIN_YES = {"ano", "yes", "ok", "pokracovat", "continue", "potvrdit", "confirm"}
SEARCH = re.compile(r"hled|vyhled|search|find|adres|address|url")
CHATS = {"slack.exe", "teams.exe", "ms-teams.exe", "whatsapp.exe", "whatsapp.root.exe", "telegram.exe", "signal.exe",
         "messenger.exe", "outlook.exe", "olk.exe", "thunderbird.exe"}
BROWSERS = {"chrome.exe", "brave.exe", "msedge.exe", "firefox.exe", "opera.exe", "vivaldi.exe"}
BUTTONS = {"ButtonControl", "SplitButtonControl", "HyperlinkControl", "MenuItemControl", "ListItemControl", "TabItemControl",
           "CheckBoxControl", "RadioButtonControl"}
WRITING = {"EditControl", "DocumentControl"}
# What can be used in a window, in words for the AI.
KINDS = {"ButtonControl": "button", "SplitButtonControl": "button", "CheckBoxControl": "switch", "RadioButtonControl": "choice",
         "MenuItemControl": "menu", "TabItemControl": "tab", "HyperlinkControl": "link", "ListItemControl": "item",
         "TreeItemControl": "item", "EditControl": "field", "ComboBoxControl": "list"}
# Parts of a scroll bar. The AI has its own step for scrolling.
SCROLLING = re.compile(r"(o (radek|stranku|sloupec) (nahoru|dolu|doleva|doprava)|(line|page|column) (up|down|left|right)|posuvnik.*|pozice|thumb)")
LABELLED = {"button", "switch", "choice", "menu", "tab"}
MOST_NAMES, MOST_TEXT = 110, 2500  # the AI has to read them all before every step
ONE_LINE = 45  # pixels; a field that is not higher holds one line, which is replaced as a whole
WHOLE = {"WindowControl", "PaneControl", "DocumentControl"}  # their name is a title, not a button


# What can be clicked, where one can write, both described in words, other text, and the title of the window in front.
Window = namedtuple("Window", "names fields things text title", defaults=[""])


class Problem(Exception):
    pass


# ---- Windows helpers -------------------------------------------------------------------------------


def png(pixels):
    """RGB pixels as a PNG picture."""
    h, w, _ = pixels.shape
    raw = np.zeros((h, w * 3 + 1), "uint8")
    raw[:, 1:] = pixels.reshape(h, -1)

    def part(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + part(b"IDAT", zlib.compress(raw.tobytes(), 4)) + part(b"IEND", b""))


def capture(box, size):
    """The screen area box = (left, top, right, bottom), scaled to size = (width, height), as RGB pixels."""
    (left, top, right, bottom), (w, h) = box, size
    screen = user32.GetDC(None)
    memory = gdi32.CreateCompatibleDC(screen)
    bitmap = gdi32.CreateCompatibleBitmap(screen, w, h)
    try:
        old = gdi32.SelectObject(memory, bitmap)
        gdi32.SetStretchBltMode(memory, 4)  # smooth scaling
        copied = gdi32.StretchBlt(memory, 0, 0, w, h, screen, left, top, right - left, bottom - top, 0x00CC0020)
        gdi32.SelectObject(memory, old)
        info = ctypes.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0), 44)
        data = ctypes.create_string_buffer(w * h * 4)
        if not copied or not gdi32.GetDIBits(memory, bitmap, 0, h, data, info, 0):
            raise Problem("I could not take a picture of that window.")
    finally:
        gdi32.DeleteDC(memory)
        gdi32.DeleteObject(bitmap)
        user32.ReleaseDC(None, screen)
    return np.frombuffer(data, "uint8").reshape(h, w, 4)[:, :, 2::-1].copy()


def owner(handle):
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    return pid.value


def class_name(handle):
    text = ctypes.create_unicode_buffer(80)
    user32.GetClassNameW(handle, text, 80)
    return text.value


def rectangle(handle):
    r = wintypes.RECT()
    if dwm.DwmGetWindowAttribute(handle, 9, ctypes.byref(r), ctypes.sizeof(r)):  # without the invisible border
        user32.GetWindowRect(handle, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def top_window(x, y):
    """The window at a point of the screen. See-through overlays are skipped by Windows."""
    return user32.GetAncestor(user32.WindowFromPoint(wintypes.POINT(int(x), int(y))), 2)


def popups(main):
    """Open menus and dialogs that belong to a window."""
    pid, found = owner(main), []

    def look(handle, _):
        if handle != main and user32.IsWindowVisible(handle) and owner(handle) == pid:
            hidden = ctypes.c_int()
            dwm.DwmGetWindowAttribute(handle, 14, ctypes.byref(hidden), 4)
            style, extra = user32.GetWindowLongW(handle, -16), user32.GetWindowLongW(handle, -20)
            menu = style & 0x80000000 and not style & 0x00C00000 and extra & 0x88  # a borderless window kept on top
            if not hidden.value and (user32.GetAncestor(handle, 3) == main or menu or class_name(handle) in MENUS):
                found.append(handle)
        return True
    user32.EnumWindows(EACH(look), None)
    return found


# ---- the tool --------------------------------------------------------------------------------------


class Screen:
    def __init__(self, control):
        self.control, self.allowed = control, control.confirm
        self.main = self.key = self.box = None  # only plain handles: Windows objects must not outlive a step
        self.app, self.exe, self.scale, self.typed, self.yes = "", "", 1, "", (None, 0)
        self.things = {}  # name -> (left, top, right, bottom) of everything found when the window was last read

    def begin(self, app, goal=""):
        """Start using a program. Returns (text, failed)."""
        return self._safely(lambda: self._begin(app, goal))

    def look(self):
        """A picture of that program as (PNG, failed), or (text, True)."""
        return self._safely(lambda: (self._picture(), False))

    def read(self, goal=""):
        """What the window says and what can be used in it, as (Window, failed), or (text, True). Much quicker than a picture."""
        return self._safely(lambda: (self._read(goal), False))

    def do(self, name, args):
        """Run one step in that program. Points go from 0 to 1000 across the last picture. Returns (text, failed)."""
        return self._safely(lambda: self._do(name, args))

    @staticmethod
    def _safely(act):
        with auto.UIAutomationInitializerInThread():
            auto.SetGlobalSearchTimeout(2)
            try:
                return act()
            except UserStop as e:
                HALT.set()
                return f"Stopped: {e}", True
            except (Problem, Stopped) as e:
                return f"Error: {e}", True
            except BadKeys as e:
                return str(e), True
            except (KeyError, TypeError, ValueError, IndexError):
                return "Error: those values cannot be used.", True

    def _begin(self, app, goal):
        refusal = self.control._refusal()
        if refusal:
            return refusal, True
        front = set(re.findall(r"\w+", fold(app))) <= ANY
        w = self._in_front() if front else self.control._open(app)
        if not w:
            raise Problem(f"There is no open window for {app or 'any program'}. Open it first.")
        if process_name(w.ProcessId) in NO_TYPING:
            raise Problem("File Explorer and the desktop cannot be used this way. Use find_file and open_file.")
        app = app if not front else process_name(w.ProcessId).removesuffix(".exe").capitalize()
        key = identity(w)
        if not self.allowed(f"Look at {app} and use it?" + (f"\n{goal[:200]}" if goal else ""), inside=key):
            return "The user said no. Nothing was done.", True
        self.main, self.key, self.app, self.exe = w.NativeWindowHandle, key, app, process_name(w.ProcessId)
        self.typed, self.yes, self.allowed.saw_screen = "", (None, 0), True
        self.allowed.programs.add(key)
        for _ in self.control._controls(w, 1):  # browsers describe their buttons only after being asked
            pass
        return f"Ready to use {app}.", False

    def _in_front(self):
        """The window the user is looking at, apart from BURDYS itself."""
        for w in auto.GetRootControl().GetChildren():
            box = w.BoundingRectangle
            if box.width() > 100 and box.height() > 100 and w.ClassName not in DESKTOP \
                    and not self.control._blocked(w.ProcessId) and not user32.IsIconic(w.NativeWindowHandle):
                return w

    def _do(self, name, args):
        if not self.main or not self.allowed.saw_screen or self.key not in self.allowed.programs:
            raise Problem("Start with a program first.")
        refusal = self.control._refusal()
        if refusal:
            return refusal, True
        self._ready()
        return self._action(name, args), False

    # ---- windows and pictures ------------------------------------------------------------------

    def _mine(self, handle):
        """Whether a window in front is this program, including its dialogs and new windows."""
        if not handle or owner(handle) != owner(self.main):
            return False
        return self.exe != "applicationframehost.exe" or user32.GetAncestor(handle, 3) == self.main

    def _ready(self):
        """Bring the program to the front. Returns its windows: the main one first, then menus and dialogs."""
        if not user32.IsWindow(self.main):
            raise Problem(f"The {self.app} window was closed.")
        front = user32.GetForegroundWindow()
        if not self._mine(front):
            self.control._front(auto.ControlFromHandle(self.main))
            dialog = user32.GetLastActivePopup(self.main)
            if dialog and dialog != self.main:
                user32.SetForegroundWindow(dialog)
            time.sleep(0.25)
            front = user32.GetForegroundWindow()
            if not self._mine(front):
                raise Problem(f"{self.app} could not be brought to the front.")
        root = user32.GetAncestor(front, 3)
        if root != self.main and class_name(front) not in MENUS and self._mine(root):
            self.main = root  # the program opened a new main window
        return [self.main, *popups(self.main)]

    def _picture(self):
        windows = self._ready()
        boxes = [b for b in map(rectangle, windows) if b[2] - b[0] > 4 and b[3] - b[1] > 4]
        x, y, w, h = (user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))  # all monitors together
        box = (max(x, min(b[0] for b in boxes)), max(y, min(b[1] for b in boxes)),
               min(x + w, max(b[2] for b in boxes)), min(y + h, max(b[3] for b in boxes)))
        if box[2] - box[0] < 5 or box[3] - box[1] < 5:
            raise Problem("That window is not on the screen.")
        self.box = box
        return self._shoot(box, min(1, WIDTH / (box[2] - box[0]), HEIGHT / (box[3] - box[1])), windows)

    @staticmethod
    def _shoot(box, scale, windows):
        size = max(1, round((box[2] - box[0]) * scale)), max(1, round((box[3] - box[1]) * scale))
        windows = set(windows)

        def foreign():
            """Cells of the picture that show another program."""
            return [(x, y) for y in range(0, size[1], CELL) for x in range(0, size[0], CELL)
                    if top_window(box[0] + min(x + CELL / 2, size[0] - 1) / scale,
                                  box[1] + min(y + CELL / 2, size[1] - 1) / scale) not in windows]
        # Checked before and after, in case something appears or disappears while the picture is taken.
        hidden = foreign()
        pixels = capture(box, size)
        for x, y in {*hidden, *foreign()}:
            pixels[max(y - CELL, 0):y + 2 * CELL, max(x - CELL, 0):x + 2 * CELL] = 0
        return png(pixels)

    # ---- names ---------------------------------------------------------------------------------

    def _read(self, goal=""):
        self._ready()
        self.things, lines, texts, title = {}, {}, [], ""
        # A dialog switches its main window off, so only the dialog can be used then.
        for handle in [*popups(self.main), *([self.main] if user32.IsWindowEnabled(self.main) else [])]:
            top = auto.ControlFromHandle(handle)
            title = title or top.Name or ""
            for c in self.control._controls(top, 4):
                kind = KINDS.get(c.ControlTypeName) or ("field" if c.ControlTypeName == "DocumentControl" and self.exe in MULTILINE else "")
                box, name = c.BoundingRectangle, " ".join((c.Name or "").split())
                if not (kind or c.ControlTypeName == "TextControl") or not (box.width() and box.height()) or c.IsOffscreen:
                    continue
                state = self._state(c, kind, box.height() >= ONE_LINE)
                if not kind or state.startswith("read-only"):
                    name = state[len("read-only “"):-1] or name  # what it says matters more than what it is called
                    label = any(lines[n][0] in LABELLED and left <= box.left and top_ <= box.top and right >= box.right and bottom >= box.bottom
                                for n, (left, top_, right, bottom) in self.things.items())
                    if re.search(r"\w", name) and not label:  # not an icon, and not the words on a button
                        texts.append(name[:1500 if kind else 400])
                    continue
                name = name[:80] or ("text field" if kind == "field" else "")
                if not name or not c.IsEnabled or kind == "button" and (
                        SCROLLING.fullmatch(fold(name)) or c.AutomationId == "DropDown"):  # the arrow of a list, called "Open"
                    continue
                if kind == "field" and state.startswith("contains") and box.height() >= ONE_LINE:  # a document, not a form field
                    texts.insert(0, state[len("contains “"):-1])
                    state = "contains the text below"
                if kind == "field" and lines.get(name, ("",))[0] == "list":  # the field inside a list with the same name
                    del self.things[name], lines[name]
                number = 1 + sum(re.sub(r" \(\d+\)$", "", other) == name for other in self.things)
                name += f" ({number})" if number > 1 else ""
                self.things[name] = box.left, box.top, box.right, box.bottom
                lines[name] = kind, state
        names = list(lines)
        if len(names) > MOST_NAMES:  # keep what fits the goal best, then what comes first
            words = {w[:5] for w in re.findall(r"\w{4,}", fold(goal))}
            names = sorted(names, key=lambda name: not any(w in fold(name) for w in words))[:MOST_NAMES]
        things = [f"{lines[n][0]}: {n}" + (f" ({lines[n][1]})" if lines[n][1] else "") for n in names]
        texts = [t for t in dict.fromkeys(texts) if t and t not in self.things]
        return Window(names, [n for n in names if lines[n][0] == "field" and lines[n][1] != "password"], "\n".join(things),
                      "\n".join(texts)[:MOST_TEXT], " ".join(title.split())[:120])

    def _state(self, c, kind, big=False):
        """What to know about a thing besides its name: whether it is on or chosen, or what a field contains."""
        def ask(pattern):
            return c.GetPattern(getattr(auto.PatternId, pattern))
        try:
            if kind == "field":
                if c.IsPassword:
                    return "password"
                most = 1500 if big else 120
                value, text = ask("ValuePattern"), ask("TextPattern") if self.exe in MULTILINE else None
                words = " ".join((text.DocumentRange.GetText(most) if text else value.Value if value else "").split())[:most]
                if value and value.IsReadOnly:
                    return f"read-only “{words}”" if words else "read-only"
                return f"contains “{words}”" if words else "empty"
            if kind in ("switch", "button", "menu"):
                switch = ask("TogglePattern")
                on = switch.ToggleState == 1 if switch else None
                return ("on" if on else "off" if kind == "switch" else "") if on is not None else ""
            if kind in ("tab", "choice", "item"):
                chosen = ask("SelectionItemPattern")
                return "selected" if chosen and chosen.IsSelected else ""
        except Exception:  # the program closed this part in the meantime, or does not answer
            pass
        return ""

    # ---- where things are ----------------------------------------------------------------------

    def _spot(self, args):
        """Where a step points: at something from the list of names, or at a point of the last picture."""
        point, name = (args.get("x"), args.get("y")), str(args.get("target") or "")
        if None not in point:
            return self._target(point, name)
        plain = fold(re.sub(r" \(\d+\)$", "", name))
        for attempt in range(2):
            left, top, right, bottom = self.things.get(name, (0, 0, 0, 0))
            x, y = (left + right) // 2, (top + bottom) // 2
            if right and self._ours(x, y) and (attempt or plain in fold(self._label(x, y))):
                return x, y
            if not attempt:
                self._read()  # it may have moved
        raise Problem(f"“{name}” cannot be clicked now. Choose something else.")

    def _place(self, point):
        """A point of the last picture, from 0 to 1000 in both directions, as a point of the screen."""
        if not self.box:
            raise Problem("Look at the window first.")
        x, y = float(point[0]), float(point[1])
        if not (0 <= x <= 1000 and 0 <= y <= 1000):
            raise Problem("That point is outside the picture.")
        left, top, right, bottom = self.box
        return min(int(left + x * (right - left) / 1000), right - 1), min(int(top + y * (bottom - top) / 1000), bottom - 1)

    def _ours(self, x, y):
        return top_window(x, y) in [self.main, *popups(self.main)]

    def _target(self, point, name=""):
        """Where to click. A small AI knows names better than exact places, so a button with the right name wins."""
        x, y = self._place(point)
        want = fold(name).strip()
        if want and want not in fold(self._label(x, y) if self._ours(x, y) else ""):
            best = None
            for handle in [*popups(self.main), self.main]:
                for c in self.control._controls(auto.ControlFromHandle(handle), 1.5):
                    label = fold(c.Name or "").strip()
                    if c.ControlTypeName in self.control.CLICKABLE and label and \
                            (label == want or len(want) > 3 and label.startswith(want)):
                        box = c.BoundingRectangle
                        middle = (box.left + box.right) // 2, (box.top + box.bottom) // 2
                        rank = label != want, abs(middle[0] - x) + abs(middle[1] - y)
                        if box.width() and box.height() and (not best or rank < best[0]) and self._ours(*middle):
                            best = rank, middle
            if best:
                x, y = best[1]
        if not self._ours(x, y):
            raise Problem(f"That point is not in {self.app}. Only this program can be used.")
        return x, y

    @staticmethod
    def _label(x, y):
        """Name of the button at a point, also when the point is on the text or icon inside it."""
        c, first = auto.ControlFromPoint(x, y), ""
        for _ in range(5):
            if not c or c.ControlTypeName in WHOLE:
                break
            name = " ".join((c.Name or "").split())
            if name and c.ControlTypeName in BUTTONS:
                return name[:80]
            first = first or name[:80]
            c = c.GetParentControl()
        return first

    @staticmethod
    def _meaning(label, handle):
        """The words that decide whether a step is asked. For a plain "Yes" that is the text of the dialog."""
        if fold(label).strip(" .!") not in PLAIN_YES:
            return label
        texts, stop = [], time.monotonic() + 1.5
        for c, _ in auto.WalkControl(auto.ControlFromHandle(handle), maxDepth=8):
            if time.monotonic() > stop or len(texts) > 30:
                break
            if c.ControlTypeName in ("TextControl", "WindowControl") and c.Name:
                texts.append(" ".join(c.Name.split())[:160])
        return f"{label} ({' '.join(texts)[:300]})"

    def _ask(self, step, key):
        """Ask about a step that cannot be undone. A yes is good for exactly this step, once, for a minute."""
        if self.yes[0] == key and time.monotonic() < self.yes[1]:
            return
        if not self.allowed(step, always=True, inside=self.key):
            raise Problem("The user said no. Do not try it another way.")
        self.yes = key, time.monotonic() + 60
        self._ready()  # the question was in front
        time.sleep(0.2)

    @staticmethod
    def _changed():
        raise Problem("The window changed while the user was deciding. They allowed this step, so do it again now.")

    # ---- steps ---------------------------------------------------------------------------------

    def _action(self, name, args):
        point = args.get("x"), args.get("y")
        if name == "wait":
            stop = time.monotonic() + 2
            while time.monotonic() < stop and not HALT.is_set():
                time.sleep(0.1)
            return "Waited."
        if name == "type":
            focus, field = auto.GetFocusedControl(), str(args.get("target") or "")
            here = focus and focus.ControlTypeName in WRITING and field in ("text field", " ".join((focus.Name or "").split())[:80])
            if (None not in point or field in self.things) and not here:  # the field to type into
                self._click("click", args)
                self._ready()
            left, top, right, bottom = self.things.get(field, (0, 0, 0, 999))
            if bottom - top < ONE_LINE:  # select what is there, so the new text replaces it
                self._focus()
                press_all(0x11, 0x41)
            return self._type(str(args["text"]))
        if name == "key":
            return self._key(str(args["text"]))
        if name in ("scroll_down", "scroll_up"):
            Mouse().move(*self._target(point if None not in point else (500, 500)))
            for _ in range(5):
                user32.mouse_event(0x0800, 0, 0, 120 if name == "scroll_up" else -120, None)
                time.sleep(0.03)
            return f"Scrolled {name.removeprefix('scroll_')}."
        if name == "drag":
            points = [self._target(point), self._target((args["x2"], args["y2"]))]
            Mouse().drag(points)
            return "Dragged."
        if name in ("click", "right_click", "double_click"):
            return self._click(name, args)
        raise Problem("That step is not available.")

    def _click(self, name, args):
        wanted = str(args.get("target") or "")
        x, y = self._spot(args)
        label = self._label(x, y)
        meaning = self._meaning(label, top_window(x, y))
        # Icons without a name are judged by what the AI says they are.
        if name != "right_click" and (ASK.search(fold(meaning or wanted)) or wanted in self.things and ASK.search(fold(wanted))):
            self._ask(f"Click “{meaning or wanted}” in {self.app}?", ("click", label or wanted))
            # A menu may have closed during the question, so check that the same button is still there.
            x, y = self._spot(args)
            if self._label(x, y) != label:
                self._changed()
            self.yes = None, 0
        Mouse().click(x, y, 2 if name == "double_click" else 1, name == "right_click")
        return f"Clicked {f'“{label}”' if label else 'there'}."

    @staticmethod
    def _focus():
        c = auto.GetFocusedControl()
        if c and c.IsPassword:
            raise Problem("That is a password field. Ask the user to fill it in.")
        return c

    def _type(self, text):
        if self.exe == "discord.exe":
            raise Problem("Discord messages are sent with send_discord_message.")
        self._focus()
        text = "".join(c for c in text[:3000] if c == "\n" or c.isprintable())
        if self.exe not in MULTILINE:
            text = text.replace("\n", " ")  # Enter could send something
        for ch in text:
            if HALT.is_set() or user32.GetAsyncKeyState(0x1B) & 0x8000:
                raise UserStop("the user pressed stop.")
            if not self._mine(user32.GetForegroundWindow()):
                raise Problem("Another window came to the front, so typing stopped.")
            if ch == "\n":
                press(0x0D, True)
                press(0x0D, False)
            else:
                auto.SendUnicodeChar(ch)
            time.sleep(0.008)
        self.typed = (self.typed + text)[-300:]
        return "Typed the text."

    def _harmless_search(self, focus):
        """Enter in a search field, with words the user said themselves."""
        said = [w[:4] for w in re.findall(r"\w+", fold(self.allowed.request))]
        words = re.findall(r"\w+", fold(self.typed))
        return bool(focus and words and SEARCH.search(fold(focus.Name or "")) and all(w[:4] in said for w in words))

    def _key(self, keys):
        combo, codes = parse_keys(keys)
        focus = self._focus()
        kind = focus.ControlTypeName if focus else ""
        if codes[-1] in (0x0D, 0x20) and kind not in WRITING or codes[-1] == 0x0D:  # these press the selected button
            if self.exe == "discord.exe":
                raise Problem("Discord messages are sent with send_discord_message.")
            label = " ".join((focus.Name or "").split())[:80] if kind in BUTTONS else ""
            meaning = self._meaning(label, user32.GetForegroundWindow()) if label else ""
            sends = codes[-1] == 0x0D and self.exe in CHATS | BROWSERS and not self._harmless_search(focus)
            if sends or ASK.search(fold(meaning)):
                what = meaning or self.typed
                self._ask(f"Press {combo} in {self.app}?" + (f"\n{what}" if what else ""), ("key", combo, label, self.typed))
                again = self._focus()
                if (again.ControlTypeName if again else "") != kind:
                    self._changed()
                self.yes = None, 0
        elif codes[-1] == 0x2E and kind not in WRITING:
            self._ask(f"Press Delete in {self.app}?", ("key", combo))
            self.yes = None, 0
        if HALT.is_set():
            raise UserStop("the user pressed stop.")
        try:
            for c in codes:
                press(c, True)
        finally:
            for c in reversed(codes):
                press(c, False)
        if codes[-1] == 0x0D:
            self.typed = ""
        return f"Pressed {combo}."
