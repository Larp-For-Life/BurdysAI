"""Listens for the name "Burdys" while the switch is on. Everything here happens on this PC and nothing is saved."""
import queue
import re
import threading
import time
from collections import deque

import numpy as np
import sounddevice as sd

from .config import ROOT, fold
from .names import alike
from .voice import RATE, find_microphone

FRAME = 512  # samples the voice detector looks at, 32 ms
GREETING = {"hej", "hey", "hei", "ahoj", "hi", "ok", "okay"}
SOUNDS_LIKE = re.compile(r"b[aeiouy]{1,2}[rl]{1,2}[dt][a-z]{0,3}[sz]{1,2}[a-z]{0,2}")  # "Birties", "Berties", "Bull Dissi"


def called(text, names):
    """What was said after the name, or None if the name is not among the first words.

    'Hej Burdysi, ztlum mě' -> 'ztlum mě'"""
    spelled, words = {fold(n).replace(" ", "") for n in names}, list(re.finditer(r"\w+", text))
    for i in range(min(3, len(words))):
        best, greeted = (0, None), i > 0 and fold(words[i - 1][0]) in GREETING
        for n in (1, 2):  # the name can be heard as two words, such as "burdy si"
            heard = fold("".join(m[0] for m in words[i:i + n]))
            # Only the real name (the first two) may be spelled a little differently, or "birds" would count too.
            score = 1 if heard in spelled else max((alike(heard, fold(name)) for name in names[:2]), default=0)
            if greeted and SOUNDS_LIKE.fullmatch(heard):  # after "hej" it may be spelled in any way that sounds similar
                score = max(score, 0.9)
            if score >= 0.8 and score > best[0]:
                best = score, words[min(i + n, len(words)) - 1].end()
        if best[1]:
            return text[best[1]:].strip(" ,.!?…-")
    return None


class Voice:
    """Silero voice detection: how likely each short piece of sound is speech."""

    def __init__(self):
        import onnxruntime
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = options.inter_op_num_threads = 1
        self.model = onnxruntime.InferenceSession(str(ROOT / "models" / "silero" / "silero_vad.onnx"), options,
                                                  providers=["CPUExecutionProvider"])
        self.reset()

    def reset(self):
        self.state, self.before = np.zeros((2, 1, 128), "float32"), np.zeros(64, "float32")

    def __call__(self, frame):
        sound = np.concatenate([self.before, frame])[None].astype("float32")
        chance, self.state = self.model.run(["output", "stateN"], {
            "input": sound, "state": self.state, "sr": np.array(RATE, "int64")})
        self.before = frame[-64:]
        return float(chance.reshape(-1)[0])


class Cutter:
    """Cuts a stream of sound into the pieces in which somebody speaks."""

    def __init__(self, voice, longest=12.0):
        self.voice, self.longest = voice, longest
        self.reset()

    def reset(self):
        self.voice.reset()
        self.recent, self.piece, self.loud, self.quiet = deque(maxlen=14), None, 0, 0  # keeps the last 0.45 s

    @property
    def hearing(self):
        return self.piece is not None

    def add(self, frame):
        """Takes 32 ms of sound at 16 kHz. Returns a finished piece, or None."""
        chance = self.voice(frame)
        if self.piece is None:
            self.recent.append(frame)
            self.loud = self.loud + 1 if chance > 0.5 else 0
            if self.loud >= 3:
                self.piece, self.quiet = list(self.recent), 0
            return None
        self.piece.append(frame)
        self.quiet = self.quiet + 1 if chance < 0.35 else 0
        if self.quiet * FRAME < 0.75 * RATE and len(self.piece) * FRAME < self.longest * RATE:
            return None
        piece = np.concatenate(self.piece)
        self.recent.clear()
        self.piece, self.loud = None, 0
        return piece


class Wake(threading.Thread):
    """on_called() runs when only the name was said. on_command(sound, words) runs when a command was spoken;
    words is what followed the name, or None if the name was not needed.

    busy() says when to ignore the microphone, for example while BURDYS is talking."""

    WAIT = 7  # seconds to start speaking after the name

    def __init__(self, config, hear, busy, on_called, on_command):
        super().__init__(daemon=True)
        self.mic, self.names = config.get("microphone", ""), config.get("wake_names", ["Burdys", "Burdysi"])
        self.hear, self.busy, self.on_called, self.on_command = hear, busy, on_called, on_command
        self.on, self.trouble = threading.Event(), lambda why: None
        self.expecting = 0  # until when the next words count as a command without the name

    def expect(self, seconds=WAIT):
        self.expecting = time.monotonic() + seconds

    def heard(self, piece):
        """Decide what a spoken piece means."""
        if time.monotonic() < self.expecting:
            self.expecting = 0
            self.on_command(piece, None)
            return
        rest = called(self.hear(piece), self.names)
        if rest is None:
            return
        if len(rest) > 2:
            self.on_command(piece, rest)
        else:
            self.on_called()
            self.expect()

    def run(self):
        while True:
            self.on.wait()
            try:
                self._listen()
            except Exception as e:
                self.on.clear()
                self.trouble(f"The wake word stopped: {e}")

    def _listen(self):
        cutter, sounds = Cutter(Voice()), queue.Queue()
        device = find_microphone(self.mic)
        info = sd.query_devices(device, "input")
        rate = int(info["default_samplerate"])
        left, was_busy = np.zeros(0, "float32"), False
        with sd.InputStream(device=device, samplerate=rate, channels=min(2, info["max_input_channels"]), dtype="float32",
                            blocksize=int(rate * 0.064), callback=lambda d, *_: sounds.put(d.mean(axis=1).copy())):
            while self.on.is_set():
                try:
                    sound = sounds.get(timeout=2)
                except queue.Empty:
                    raise RuntimeError("no sound is coming from the microphone") from None
                if self.busy():
                    was_busy = True
                    continue
                if was_busy:  # skip the echo of BURDYS's own last word
                    was_busy, left = False, left[:0]
                    time.sleep(0.4)
                    while not sounds.empty():
                        sounds.get_nowait()
                    cutter.reset()
                    if self.expecting:
                        self.expect()
                    continue
                left = np.concatenate([left, shrink(sound, rate)])
                while len(left) >= FRAME:
                    piece = cutter.add(left[:FRAME])
                    left = left[FRAME:]
                    if piece is not None:
                        self.heard(piece)
                        break


def shrink(sound, rate):
    """Sound at 16 kHz. Averages neighbouring samples, which is enough for speech."""
    n = round(len(sound) * RATE / rate)
    edges = np.linspace(0, len(sound), n + 1)
    total = np.concatenate([[0], np.cumsum(sound, dtype="float64")])
    return (np.diff(np.interp(edges, np.arange(len(total)), total)) / np.diff(edges)).astype("float32")
