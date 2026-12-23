"""The real window, but hidden: what Python says must appear in it."""
import time

import webview

from burdys.config import ROOT


class Api:
    """What the page asks for when it starts."""

    def state(self):
        return {"company": "LFL · test", "brain": "free/model:9b", "voice": True, "language": "auto", "wake": False,
                "keys": ["F9", "F10"], "messages": [], "items": [], "files": [], "failed": []}


def test_messages_from_python_reach_the_window():
    window, seen = webview.create_window("BURDYS test", str(ROOT / "ui" / "index.html"), js_api=Api(), hidden=True), {}

    def page(until):
        stop = time.monotonic() + 15
        while time.monotonic() < stop:
            text = window.evaluate_js("document.body.innerText") or ""
            if until in text:
                return text
            time.sleep(0.1)
        return text

    def talk():
        try:
            window.events.loaded.wait(20)
            seen["start"] = page("LFL · test")
            for call in ('burdys("answer", "Ahoj <b>světe</b>")', 'burdys("confirm", {"id": 1, "text": "Poslat zprávu?"})'):
                window.evaluate_js(call)
            seen["end"] = page("Poslat zprávu?")
            # Without this, Windows opens the window menu and the window shows nothing until the next key press.
            seen["f10"] = window.evaluate_js("window.dispatchEvent(new KeyboardEvent('keydown', {key: 'F10', cancelable: true}))")
        finally:
            window.destroy()
    webview.start(talk)
    assert "LFL · test" in seen["start"] and "model:9b" in seen["start"]
    assert "Ahoj <b>světe</b>" in seen["end"] and "Poslat zprávu?" in seen["end"]
    assert seen["f10"] is False  # the page keeps the key to itself
