"""F9, F10, the wake word and hearing, without a microphone."""
import threading
import time
from types import SimpleNamespace as NS

import numpy as np
import pytest

from burdys.config import load, merge
from burdys.hotkeys import Hotkeys
from burdys.tools.control import HALT, KEYS
from burdys.voice import RATE, Ears, resample
from burdys.wake import FRAME, Cutter, Wake, called, shrink

NAMES = load()["wake_names"]


def test_hold_f9_to_talk_and_f10_to_stop():
    down, log, released = set(), [], threading.Event()
    keys = Hotkeys("f9", "f10", lambda: log.append("talk") or True, released.set, lambda: log.append("stop"),
                   is_down=lambda code: code in down)
    for state in ({KEYS["f9"]}, {KEYS["f9"]}, set()):
        down.clear()
        down.update(state)
        keys.check()
    assert log == ["talk"] and released.wait(2)
    down.update({KEYS["ctrl"], KEYS["f9"]})  # a shortcut of another program
    keys.check()
    assert log == ["talk"]
    down.clear()
    keys.check()
    down.add(KEYS["f10"])
    keys.check()
    keys.check()
    assert log == ["talk", "stop"]


@pytest.mark.parametrize("text, rest", [
    ("Burdy si otevři Spotify.", "otevři Spotify"), ("Budis, kolik je hodin.", "kolik je hodin"),
    ("Hej buldysi tlum mě.", "tlum mě"), ("Birds are singing.", None), ("Budík mi zazvonil v šest.", None),
    ("Bude to dobrý, neboj.", None), ("Buddies are coming.", None),
    ("Hej Burdysi, ztlum mě.", "ztlum mě"), ("Burdys, open Notepad.", "open Notepad"), ("Hey, Burdys!", ""),
    ("Birdies, what day is it?", "what day is it"), ("Hej, Burdisi. Otevři Spotify", "Otevři Spotify"),
    ("Hej, bůh jsi, stlum mě.", "stlum mě"), ("Hej, bur disi! Kolik je hodin?", "Kolik je hodin"), ("Budu si to pamatovat.", None),
    ("Zítra jdeme na larp.", None), ("Birds are singing outside.", None), ("Hey buddy, come here.", None),
    ("I was talking to Burdys yesterday", None), ("", None)])
def test_only_the_name_at_the_start_counts(text, rest):
    assert called(text, NAMES) == rest


@pytest.mark.parametrize("text, rest", [
    ("Hey Birties open notepad", "open notepad"), ("Hej, Bertie's, ztlum mě.", "ztlum mě"), ("Hej, buldsi!", ""), ("Hey Bull Dissi", ""),
    # Only right after a greeting, and only if it really sounds like the name.
    ("Birties open notepad", None), ("My buddies are coming", None), ("Hey buddies, look", None), ("Hej, brácho, pojď sem", None),
    ("Hey Marty's here", None), ("Hej, budeš tam?", None), ("Hey bodies of water", None)])
def test_after_a_greeting_the_name_may_sound_different(text, rest):
    assert called(text, NAMES) == rest


class FakeVoice:
    def __call__(self, frame): return float(abs(frame[0]) > 0.1)
    def reset(self): pass


def frames(seconds, level):
    return [np.full(FRAME, level, "float32")] * round(seconds * RATE / FRAME)


def test_speech_is_cut_into_pieces():
    cutter = Cutter(FakeVoice(), longest=4)
    pieces = [p for f in frames(2, 0) + frames(1, 1) + frames(2, 0) for p in [cutter.add(f)] if p is not None]
    assert len(pieces) == 1 and 1.4 < len(pieces[0]) / RATE < 2.4  # one second of speech with a little silence around it
    assert [p for f in frames(0.05, 1) + frames(2, 0) for p in [cutter.add(f)] if p is not None] == []  # a click
    long = [p for f in frames(9, 1) for p in [cutter.add(f)] if p is not None]
    assert len(long) == 2 and all(len(p) / RATE < 4.1 for p in long)


def test_wake_word_decides_what_is_a_command():
    said, log = {}, []
    wake = Wake({"wake_names": NAMES}, lambda piece: said["text"], lambda: False,
                lambda: log.append("yes?"), lambda piece, rest: log.append(rest))

    def hear(text):
        said["text"] = text
        wake.heard(np.zeros(10))
    hear("Nějaký rozhovor o počasí.")
    assert log == []
    hear("Hej Burdysi!")
    assert log == ["yes?"]
    hear("Otevři Spotify.")  # right after the name, so no name is needed
    assert log == ["yes?", None]
    hear("Otevři Spotify.")
    assert log == ["yes?", None]
    hear("Burdysi, otevři Spotify.")
    assert log == ["yes?", None, "otevři Spotify"]


def test_sound_is_converted_to_another_rate():
    tone = np.sin(np.arange(48000) / 48000 * 2 * np.pi * 440).astype("float32")
    for made in (resample(tone, 48000), shrink(tone, 48000)):
        assert len(made) == RATE and made.dtype == np.float32
        expected = np.sin(np.arange(RATE) / RATE * 2 * np.pi * 440)
        assert np.abs(made[100:-100] - expected[100:-100]).mean() < 0.05


def test_a_quiet_recording_is_made_louder_before_it_is_understood():
    got, ears = [], Ears({})
    ears._model = NS(recognize=lambda sound, sample_rate: got.append((np.abs(sound).max(), len(sound), sample_rate)) or " ahoj ")
    quiet = (np.sin(np.arange(16000) / 20) * 0.02).astype("float32")
    assert ears.transcribe(quiet) == "ahoj" and got[0][0] > 0.4 and got[0][1:] == (24000, 16000)
    assert ears.transcribe(np.zeros(0, "float32")) == "" and len(got) == 1


def test_private_settings_are_added():
    base = {"names": {"Discord": ["x"]}, "microphone": "", "voices": {"cs": "a"}}
    assert merge(base, {"names": {"Petr": []}, "microphone": "M"}) == {
        "names": {"Discord": ["x"], "Petr": []}, "microphone": "M", "voices": {"cs": "a"}}
    assert base["microphone"] == ""


@pytest.fixture
def api():
    import main
    from burdys.db import DB
    a = main.Api(load(), DB(":memory:"))
    a._voice_on, a.events = False, []
    a._emit = lambda event, data=None: a.events.append(event)
    HALT.clear()
    yield a
    HALT.clear()


def test_the_ai_gets_ready_while_the_user_is_speaking(api):
    calls, loaded = [], []
    api._ears.start, api._ears.load = lambda: calls.append("microphone"), lambda: calls.append("hearing")
    api._brain.client, api._brain.wake = NS(ps=lambda: NS(models=loaded)), lambda: calls.append("AI")
    assert api.listen()
    stop = time.monotonic() + 2
    while len(calls) < 3 and time.monotonic() < stop:
        time.sleep(0.01)
    assert calls == ["microphone", "hearing", "AI"]
    loaded.append(NS(model=api._cfg["model"]))  # still there, so nothing has to be loaded
    api._get_ready()
    assert calls[3:] == ["hearing"]


def test_stop_key_answers_an_open_question_with_no(api):
    answers = []
    t = threading.Thread(target=lambda: answers.append(api._confirm("Send it?")))
    t.start()
    while "confirm" not in api.events:
        time.sleep(0.01)
    api.stop()
    t.join(3)
    assert answers == [False] and HALT.is_set() and "confirm_done" in api.events


def test_only_the_shown_question_can_be_allowed(api):
    answers = []
    t = threading.Thread(target=lambda: answers.append(api._confirm("Send it?")))
    t.start()
    while "confirm" not in api.events:
        time.sleep(0.01)
    api.confirm(api._question - 1, True)  # an old question
    assert t.is_alive()
    api.confirm(api._question, True)
    t.join(3)
    assert answers == [True]


def test_wake_word_is_off_by_default_and_remembered(api):
    assert api.state()["wake"] is False and not api._wake_word.on.is_set()
    api.set_wake(True)
    assert api.state()["wake"] is True and api._wake_word.on.is_set()
    api._busy.acquire()
    assert api._deaf()  # it does not listen while BURDYS works
    api._busy.release()


def test_stop_while_recording_throws_the_recording_away(api):
    class Stream:
        def stop(self): pass
        def close(self): pass
    api._ears._stream = Stream()
    api.stop()
    assert not api._ears.recording
    api._understand = lambda *a: pytest.fail("the stopped recording was used")
    api.listen_done()
