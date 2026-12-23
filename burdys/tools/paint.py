"""Draws in Microsoft Paint (Malování) with the real mouse, from simple shapes the AI plans."""
import itertools
import math
import re
import time

import numpy as np
import uiautomation as auto

from ..config import fold
from .control import Mouse, Stopped, press, with_windows

# Position of each colour in Paint's palette: (column, row).
COLORS = {"black": (0, 0), "dark gray": (1, 0), "dark red": (2, 0), "red": (3, 0), "orange": (4, 0), "yellow": (5, 0),
          "green": (6, 0), "light blue": (7, 0), "blue": (8, 0), "purple": (9, 0), "white": (0, 1), "gray": (1, 1),
          "brown": (2, 1), "pink": (3, 1), "gold": (4, 1), "cream": (5, 1), "lime": (6, 1), "sky blue": (7, 1),
          "blue gray": (8, 1), "lavender": (9, 1)}
COLORS_ORDER = list(COLORS)
PENCIL, BUCKET = {"tuzka", "pencil"}, {"vyplnit barvou", "fill with color", "fill with colour"}

PROMPT = f"""You plan simple colourful cartoon drawings made of shapes. The canvas is 160 wide and 100 high.
x goes right, y goes DOWN: y=0 is the top, y=100 the bottom.
Write one shape per line, like this: name: shape numbers colour
Shapes and their numbers:
rect left top right bottom
circle centre-x centre-y radius
polygon x1 y1 x2 y2 x3 y3 ... (closed and filled)
line x1 y1 x2 y2 ... (open, for thin details)
Colours: {", ".join(COLORS)}.
Every shape is one flat colour without an outline, so shapes that touch need different colours.
Start with the background. Draw big parts first and small details on top. Parts of one object must touch.
Use the whole canvas and 8 to 18 shapes. Write only these lines, nothing else.

Example, a house:
sky: rect 0 0 160 78 sky blue
grass: rect 0 78 160 100 lime
wall: rect 50 42 110 84 cream
roof: polygon 44 42 80 14 116 42 red
chimney: rect 96 12 104 28 brown
door: rect 73 60 87 84 brown
door knob: circle 84 73 1 gold
left window: rect 55 50 68 62 light blue
right window: rect 92 50 105 62 light blue
sun: circle 140 18 9 yellow
tree trunk: rect 22 58 28 86 brown
tree top: circle 25 46 14 green

Example, a cat:
background: rect 0 0 160 80 cream
floor: rect 0 80 160 100 brown
tail: polygon 98 78 124 60 122 38 130 36 134 62 104 88 orange
body: circle 80 70 24 orange
left ear: polygon 62 30 62 8 80 20 orange
right ear: polygon 98 30 98 8 80 20 orange
head: circle 80 34 20 orange
belly: circle 80 74 13 gold
left eye: circle 73 31 3 black
right eye: circle 87 31 3 black
nose: polygon 77 38 83 38 80 42 pink
left whiskers: line 70 41 52 38 black
right whiskers: line 90 41 108 38 black

If the user wants something from an example, copy that example and change only what they asked for.
For anything else, design it yourself the same way: background, then body, then head and limbs joined to the body,
then small details such as eyes. Think about where each part really is. The main object is big and in the middle."""
LINE = re.compile(rf"\W*(.+?)\W*[:|]\W*(rect|circle|polygon|line)\b([-\d.,;()\[\]\s]+)({'|'.join(sorted(COLORS, key=len, reverse=True))})\b", re.I)
MOST_SHAPES = 28  # in the AI's own designs, in case it does not find an end


def shapes_in(lines):
    """The shapes in the AI's plan, one by one. Lines that make no sense are skipped."""
    for m in itertools.islice(filter(None, map(LINE.match, lines)), MOST_SHAPES):
        yield {"part": m[1].strip(), "shape": m[2].lower(), "color": m[4].lower(),
               "numbers": [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", m[3])]}


def outline(shape, numbers):
    """Points on the 160x100 canvas, or None if the AI gave unusable numbers."""
    n = [float(v) for v in numbers]
    if shape == "circle" and len(n) >= 3:
        x, y, r = n[0], n[1], min(abs(n[2]), 48)
        k = 16 if r < 3 else 28 if r < 12 else 44  # enough points to look round, but every point takes time
        pts = [(x + r * math.cos(a * 2 * math.pi / k), y + r * math.sin(a * 2 * math.pi / k)) for a in range(k + 1)]
    elif shape == "rect" and len(n) >= 4:
        l, r = sorted((n[0], n[2]))
        t, b = sorted((n[1], n[3]))
        pts = [(l, t), (r, t), (r, b), (l, b), (l, t)]
    else:
        pts = list(zip(n[::2], n[1::2]))
        if len(pts) < (3 if shape == "polygon" else 2):
            return None
        if shape == "polygon" and pts[0] != pts[-1]:
            pts.append(pts[0])
    pts = [(min(max(x, 1), 159), min(max(y, 1), 99)) for x, y in pts]
    size = max(max(p[0] for p in pts) - min(p[0] for p in pts), max(p[1] for p in pts) - min(p[1] for p in pts))
    return pts if size >= 1 else None


class Sketch:
    """A small copy of the picture, used to work out where the paint bucket must click.

    A new shape can lie on top of several older ones. Each old area inside it needs its own click.
    """
    SCALE = 4

    def __init__(self):
        self.px = np.full((100 * self.SCALE, 160 * self.SCALE), COLORS_ORDER.index("white"), "int16")

    def add(self, shape, pts, color):
        value = COLORS_ORDER.index(color)
        line = self._stroke(pts)
        self.px[line] = value
        if shape == "line":
            return []
        todo, clicks = self._interior(pts) & ~line, []
        for _ in range(12):
            left = todo & (self.px != value)
            spot = self._deepest(left)
            if spot is None:
                break
            clicks.append(((spot[1] + 0.5) / self.SCALE, (spot[0] + 0.5) / self.SCALE))
            self._flood(spot, value)
        return clicks

    def _stroke(self, pts):
        mask = np.zeros(self.px.shape, bool)
        h, w = mask.shape
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            n = int(max(abs(x2 - x1), abs(y2 - y1)) * self.SCALE * 2) + 2
            xs = (np.linspace(x1, x2, n) * self.SCALE).astype(int)
            ys = (np.linspace(y1, y2, n) * self.SCALE).astype(int)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    mask[np.clip(ys + dy, 0, h - 1), np.clip(xs + dx, 0, w - 1)] = True
        return mask

    def _interior(self, pts):
        h, w = self.px.shape
        y, x = np.mgrid[0:h, 0:w]
        x, y, odd = (x + 0.5) / self.SCALE, (y + 0.5) / self.SCALE, np.zeros((h, w), bool)
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if y1 != y2:
                odd ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
        return odd

    @staticmethod
    def _deepest(mask):
        """The point furthest from the edge of an area, or None if what is left is too thin to hit."""
        last, depth = None, 0
        while mask.any():
            last, depth = mask, depth + 1
            m = np.pad(mask, 1)
            mask = m[1:-1, 1:-1] & m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:]
        return tuple(int(v) for v in np.argwhere(last)[0]) if depth >= 2 else None

    def _flood(self, spot, value):
        old, todo = self.px[spot], [spot]
        if old == value:
            return
        h, w = self.px.shape
        self.px[spot] = value
        while todo:
            y, x = todo.pop()
            for y, x in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= y < h and 0 <= x < w and self.px[y, x] == old:
                    self.px[y, x] = value
                    todo.append((y, x))


class Paint:
    def __init__(self, control):
        self.control = control

    @with_windows
    def draw(self, subject, shapes):
        """Draw shapes one by one. They may still be coming in while the first ones are drawn."""
        refused = self.control._refusal()
        if refused:
            return refused
        if self.control.confirm.strict and not self.control.confirm(f"Draw “{subject}” in Paint with the mouse?"):
            return "The user said no. Nothing was drawn."
        steps = self._steps(shapes)
        first = next(steps, None)  # Paint only opens once there is something to draw
        if not first:
            return "Error: the drawing plan was not usable. Try again."
        # Always a fresh window, so an open picture is never painted over.
        old = {w.NativeWindowHandle for w in self._windows()}
        said = self.control.launch("Malování")
        if not said.startswith("Opening"):
            return said
        w, stop = None, time.monotonic() + 15
        while not w and time.monotonic() < stop:
            time.sleep(0.4)
            w = next((x for x in self._windows() if x.NativeWindowHandle not in old), None)
        if not w:
            return "Error: Paint did not open."
        time.sleep(0.8)
        if not w.IsMaximize():
            w.Maximize()
            time.sleep(0.5)
        self.control._front(w)
        self._render(w, itertools.chain([first], steps))
        return f"Drew {subject} in Paint."

    @staticmethod
    def _steps(shapes):
        """(shape, outline, colour, where to click with the paint bucket) for every usable shape."""
        sketch = Sketch()
        for s in shapes:
            pts, color = outline(s["shape"], s["numbers"]), s["color"] if s["color"] in COLORS else "black"
            if pts:
                yield s["shape"], pts, color, sketch.add(s["shape"], pts, color)

    @staticmethod
    def _windows():
        return [w for w in auto.GetRootControl().GetChildren() if w.ClassName == "MSPaintApp"]

    def _render(self, w, steps):
        found, palette, size = {}, None, None
        view = None
        for c, _ in auto.WalkControl(w, maxDepth=16):
            name, box = fold(c.Name or ""), c.BoundingRectangle
            if c.ControlTypeName == "ButtonControl" and name in PENCIL | BUCKET:
                found["pencil" if name in PENCIL else "bucket"] = box
            elif name in ("barva 2", "color 2", "colour 2"):
                left = box.right
            elif name in ("upravit barvy", "edit colors", "edit colours"):
                palette = (left, box.top, box.left, box.bottom)
            elif c.ClassName == "MSPaintView":
                view = box
            elif c.ControlTypeName == "TextControl" and (m := re.search(r"(\d+)\s*×\s*(\d+)", c.Name or "")):
                size = (int(m[1]), int(m[2]))
        if len(found) < 2 or not palette or not view:
            raise Stopped("this version of Paint looks different from the one I know.")
        width = min(view.width() - 40, (size or (800, 600))[0] - 20)
        height = min(view.height() - 40, (size or (800, 600))[1] - 20)
        scale = min(width / 160, height / 100)
        x0, y0 = view.left + 15 + (width - 160 * scale) / 2, view.top + 15
        mouse, state = Mouse(), {"tool": None, "color": None, "thick": False}

        def guard():
            if not self.control._is_front(w):
                raise Stopped("another window came to the front.")

        def pick(tool, color):
            guard()
            if state["tool"] != tool:
                b = found[tool]
                mouse.tap((b.left + b.right) // 2, (b.top + b.bottom) // 2)
                state["tool"] = tool
                if tool == "pencil" and not state["thick"]:
                    for _ in range(3):  # Ctrl and + on the number pad makes the line thicker
                        for code, down in ((0x11, True), (0x6B, True), (0x6B, False), (0x11, False)):
                            press(code, down)
                        time.sleep(0.05)
                    state["thick"] = True
            if state["color"] != color:
                col, row = COLORS[color]
                mouse.tap(palette[0] + (col + 0.5) * (palette[2] - palette[0]) / 10,
                          palette[1] + (row + 0.5) * (palette[3] - palette[1]) / 3)
                state["color"] = color

        def at(p):
            return x0 + p[0] * scale, y0 + p[1] * scale

        for _, pts, color, clicks in steps:
            mouse.check()
            pick("pencil", color)
            mouse.trace([at(p) for p in pts], guard)
            if clicks:
                pick("bucket", color)
            for spot in clicks:
                guard()
                mouse.tap(*at(spot))
