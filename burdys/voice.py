import queue
import re
import threading
import time

import numpy as np
import sounddevice as sd

from .brain import language
from .config import ROOT

RATE = 16000
MAX_SECONDS = 60


def sentences(buffer):
    """Split streamed text into finished sentences and the unfinished rest."""
    parts = re.split(r"(?<=[.!?…])\s+(?=[^\W\d_a-z])|\n+", buffer)
    return [p.strip() for p in parts[:-1] if p.strip()], parts[-1]


def find_microphone(name, devices=None):
    """First input whose name contains the configured text, or None for the Windows default.

    Prefers the WASAPI version of a microphone, which records at its full quality."""
    found = [i for i, d in enumerate(sd.query_devices() if devices is None else devices)
             if name and d["max_input_channels"] > 0 and name.casefold() in d["name"].casefold()]
    if devices is None:
        found.sort(key=lambda i: "WASAPI" not in sd.query_hostapis(sd.query_devices(i)["hostapi"])["name"])
    return found[0] if found else None


def resample(audio, rate, to=RATE):
    """The same sound at another sample rate."""
    if rate == to or not len(audio):
        return audio
    n = round(len(audio) * to / rate)
    spectrum = np.zeros(n // 2 + 1, "complex128")
    full = np.fft.rfft(audio)[:len(spectrum)]
    spectrum[:len(full)] = full
    return (np.fft.irfft(spectrum, n) * (n / len(audio))).astype("float32")


class Ears:
    """Records the microphone and turns speech into text with Parakeet v3 (NVIDIA), all on this PC.

    It runs on the processor, because the graphics card is full with the AI, and tells Czech and English apart itself.
    Whisper large-v3-turbo made about as many mistakes in Czech but needed 20 seconds per sentence here instead of 1."""

    def __init__(self, config):
        self.mic = config.get("microphone", "")
        self._model, self._stream, self._parts, self._rate = None, None, [], RATE
        self._lock = threading.Lock()

    @property
    def recording(self):
        return self._stream is not None

    def load(self):
        """The speech model. Loaded early, so the first command is not slow."""
        with self._lock:
            if self._model is None:
                import onnx_asr
                path = ROOT / "models" / "parakeet-v3"
                if not (path / "encoder-model.int8.onnx").exists():
                    raise RuntimeError("The speech model is missing. Run setup.ps1.")
                self._model = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v3", str(path), quantization="int8",
                                                  providers=["CPUExecutionProvider"])
            return self._model

    def unload(self):
        with self._lock:
            self._model = None

    def start(self):
        """Open the microphone. Returns once sound really arrives, so no first word is lost."""
        self.cancel()
        self._parts, size, live = [], 0, threading.Event()
        device = find_microphone(self.mic)
        info = sd.query_devices(device, "input")
        self._rate = int(info["default_samplerate"])
        if self._rate not in (16000, 22050, 24000, 32000, 44100, 48000):
            self._rate = 48000

        def hear(data, frames, when, status):
            nonlocal size
            live.set()
            if size < self._rate * MAX_SECONDS:
                size += frames
                self._parts.append(data.mean(axis=1))

        self._stream = sd.InputStream(device=device, samplerate=self._rate,
                                      channels=min(2, info["max_input_channels"]), dtype="float32", callback=hear)
        self._stream.start()
        if not live.wait(3):
            self.cancel()
            raise RuntimeError("no sound is coming from it")

    def cancel(self):
        stream, self._stream = self._stream, None
        if stream:
            stream.stop()
            stream.close()

    def finish(self):
        """Stop recording. Returns (sound, sample rate), with no sound if nothing was said."""
        time.sleep(0.35)  # people let go of the button during their last word
        self.cancel()
        audio = np.concatenate(self._parts) if self._parts else np.zeros(0, "float32")
        self._parts = []
        if len(audio) < self._rate * 0.7 or np.abs(audio).max() < 0.005:
            audio = audio[:0]
        return audio, self._rate

    def transcribe(self, audio, rate=RATE):
        """Text of a recording."""
        if not len(audio):
            return ""
        # Quiet microphones are brought up to a normal level. A little silence protects the first and last word.
        audio = audio - audio.mean()
        loud = float(np.percentile(np.abs(audio), 99.5))  # ignores single clicks, such as the mouse button
        audio = np.clip(audio * min(0.5 / max(loud, 1e-4), 30), -1, 1)
        pad = np.zeros(rate // 4, "float32")
        audio = np.concatenate([pad, audio, pad]).astype("float32")
        return self.load().recognize(audio, sample_rate=rate).strip()


class Mouth:
    """Speaks queued sentences in the background so talking starts before the answer is complete."""

    def __init__(self, config, on_state=lambda speaking: None, on_error=lambda e: None):
        self.names, self.on_state, self.on_error = config["voices"], on_state, on_error
        self._voices, self._queue, self._turn, self.speaking = {}, queue.Queue(), 0, False
        threading.Thread(target=self._work, daemon=True).start()

    def _voice(self, lang):
        if lang not in self._voices:
            from piper import PiperVoice
            path = ROOT / "models" / "piper" / f"{self.names[lang]}.onnx"
            self._voices[lang] = PiperVoice.load(str(path))
        return self._voices[lang]

    def render(self, text, lang):
        parts = list(self._voice(lang).synthesize(text))
        return np.concatenate([p.audio_float_array for p in parts]), parts[0].sample_rate

    def say(self, text, lang=None):
        text = re.sub(r"[*_`#]", "", text)
        if re.search(r"\w", text):
            self.speaking = True
            self._queue.put((self._turn, text, lang or language(text)))

    def stop(self):
        self._turn += 1
        sd.stop()

    def _work(self):
        while True:
            turn, text, lang = self._queue.get()
            if turn != self._turn:
                self.speaking = not self._queue.empty()
                continue
            try:
                audio, rate = self.render(text, lang)
                if turn != self._turn:
                    self.speaking = not self._queue.empty()
                    continue
                self.on_state(True)
                sd.play(audio, rate)
                sd.wait()
            except Exception as e:
                self.on_error(f"Voice: {e}")
            if self._queue.empty():
                self.speaking = False
                self.on_state(False)
