"""Rules for looking at and using a program, with pretend windows: nothing on the PC is touched."""
import struct
import zlib
from types import SimpleNamespace as NS

import numpy as np
import pytest

from burdys.eyes import STEPS, Eyes, as_json, forms
from burdys.permission import Permission
from burdys.tools import screen as module
from burdys.tools.control import HALT, Control

MAIN, DIALOG, OTHER = 100, 101, 200  # window numbers


class Windows:
    """Stands in for user32: one program with a window at (0, 0)-(400, 200), and another program."""

    def __init__(self):
        self.front, self.open, self.enabled = MAIN, [MAIN], True

    def __getattr__(self, name):
        return lambda *a: 0

    def IsWindow(self, handle): return handle in self.open
    def IsWindowEnabled(self, handle): return self.enabled
    def GetForegroundWindow(self): return self.front
    def GetAncestor(self, handle, kind): return MAIN if kind == 3 and handle == DIALOG else handle
    def GetSystemMetrics(self, i): return {76: 0, 77: 0, 78: 1920, 79: 1080}[i]


def button(name, left, top, kind="ButtonControl", hidden=False, enabled=True, password=False, **patterns):
    box = NS(left=left, top=top, right=left + 20, bottom=top + 10, width=lambda: 20, height=lambda: 10)
    return NS(Name=name, ControlTypeName=kind, BoundingRectangle=box, GetParentControl=lambda: None, IsOffscreen=hidden,
              IsEnabled=enabled, IsPassword=password, AutomationId="", GetPattern=lambda name: patterns.get(name))


@pytest.fixture
def world(monkeypatch):
    w = NS(open=["App"], asked=[], answer=True, done=[], windows=Windows(), exe="app.exe", foreign=lambda x, y: x >= 200, popups=[],
           label="", kind="ButtonControl", focus=NS(IsPassword=False, ControlTypeName="EditControl", Name=""), texts=[], named=[])
    control = NS(_refusal=lambda: None, _controls=lambda *a: w.named, _front=lambda window: setattr(w.windows, "front", MAIN),
                 CLICKABLE={"ButtonControl"}, confirm=Permission(lambda q: w.asked.append(q) or w.answer),
                 _window=lambda app, wait=8: NS(NativeWindowHandle=MAIN, ProcessId=1) if app in w.open else None,
                 launch=lambda app: w.open.append(app) or f"Opening {app}." if app == "Closed" else f"No installed app is called {app}.")
    control._open = lambda app: Control._open(control, app)
    monkeypatch.setattr(module, "user32", w.windows)
    monkeypatch.setattr(module, "owner", lambda handle: 2 if handle == OTHER else 1)
    monkeypatch.setattr(module, "process_name", lambda pid: w.exe)
    monkeypatch.setattr(module, "identity", lambda window: window.ProcessId)
    monkeypatch.setattr(module, "class_name", lambda handle: "Window")
    monkeypatch.setattr(module, "rectangle", lambda handle: (0, 0, 400, 200))
    monkeypatch.setattr(module, "popups", lambda main: w.popups)
    monkeypatch.setattr(module, "top_window", lambda x, y: OTHER if w.foreign(x, y) else w.popups[-1] if w.popups else MAIN)
    monkeypatch.setattr(module, "capture", lambda box, size: np.full((size[1], size[0], 3), 200, "uint8"))
    monkeypatch.setattr(module, "press", lambda code, down: down and w.done.append(("key", code)))
    monkeypatch.setattr(module, "press_all", lambda *codes: w.done.extend(("key", code) for code in codes))
    monkeypatch.setattr(module.time, "sleep", lambda s: None)
    monkeypatch.setattr(module, "Mouse", lambda: NS(
        click=lambda x, y, times, right: w.done.append(("click", x, y, times, right)),
        drag=lambda points: w.done.append(("drag", points)), move=lambda x, y: None))

    class Library:
        def __enter__(self): pass
        def __exit__(self, *a): pass
    monkeypatch.setattr(module, "auto", NS(
        UIAutomationInitializerInThread=Library, SetGlobalSearchTimeout=lambda s: None,
        ControlFromPoint=lambda x, y: NS(Name=w.label, ControlTypeName=w.kind if w.label else "", GetParentControl=lambda: None),
        PatternId=NS(ValuePattern="value", TextPattern="text", TogglePattern="toggle", SelectionItemPattern="selection"),
        ControlFromHandle=lambda handle: NS(Name="Okno"), GetFocusedControl=lambda: w.focus,
        WalkControl=lambda c, maxDepth: [(NS(ControlTypeName="TextControl", Name=t), 1) for t in w.texts],
        SendUnicodeChar=lambda ch: w.done.append(("char", ch))))
    HALT.clear()
    control.confirm.start("find the weather")
    w.screen, w.permission = module.Screen(control), control.confirm
    yield w
    HALT.clear()


def test_a_closed_program_is_opened_first(world):
    assert world.screen.begin("Closed", "find the weather") == ("Ready to use Closed.", False) and world.open == ["App", "Closed"]
    world.screen._in_front = lambda: NS(NativeWindowHandle=MAIN, ProcessId=1)
    for name in ("", "screen", "Monitor", "my main screen", "aktivní okno"):  # no program is named
        assert world.screen.begin(name) == ("Ready to use App.", False), name
    text, failed = world.screen.begin("Nonsense")
    assert failed and "no open window for Nonsense" in text


def begin(w):
    out, failed = w.screen.begin("App")
    assert not failed, out
    w.screen.look()
    w.asked.clear()


def pixels(data):
    width, height = struct.unpack(">II", data[16:24])
    at, body = 8, b""
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        body += data[at + 8:at + 8 + size] if kind == b"IDAT" else b""
        at += size + 12
    return np.frombuffer(zlib.decompress(body), "uint8").reshape(height, width * 3 + 1)[:, 1:].reshape(height, width, 3)


def test_asks_once_and_hides_other_programs(world):
    assert world.screen.begin("App", "write hi") == ("Ready to use App.", False)
    assert len(world.asked) == 1 and "App" in world.asked[0] and "write hi" in world.asked[0]
    picture = pixels(world.screen.look()[0])
    assert picture.shape == (200, 400, 3)
    assert (picture[:, :180] == 200).all() and (picture[:, 200:] == 0).all()
    world.screen.do("click", {"x": 125, "y": 300})
    world.screen.do("type", {"text": "hi"})
    assert len(world.asked) == 1
    assert world.done == [("click", 50, 60, 1, False), ("char", "h"), ("char", "i")]


def test_no_means_no_picture(world):
    world.answer = False
    assert world.screen.begin("App") == ("The user said no. Nothing was done.", True)
    assert world.screen.do("click", {"x": 1, "y": 1}) == ("Error: Start with a program first.", True)
    assert world.screen.look()[1]


def test_a_new_task_needs_a_new_permission(world):
    begin(world)
    world.permission.start("something else")
    assert world.screen.do("click", {"x": 5, "y": 5})[1] and world.done == []


def test_clicks_outside_the_program_are_refused(world):
    begin(world)
    for x, y in ((750, 250), (1001, 50), (-5, 5)):
        for action in ("click", "right_click", "double_click"):
            out, failed = world.screen.do(action, {"x": x, "y": y})
            assert failed and out.startswith("Error")
    assert world.screen.do("drag", {"x": 5, "y": 5, "x2": 900, "y2": 5})[1]
    assert world.done == []


def test_a_button_with_the_right_name_beats_the_exact_place(world):
    begin(world)
    world.named = [button("Zavřít", 10, 10), button("Uložit jako", 100, 50), button("Uložit", 60, 80), button("Uložit", 300, 80)]
    world.screen.do("click", {"x": 200, "y": 100, "target": "Uložit"})
    assert world.done == [("click", 70, 85, 1, False)]  # not "Uložit jako", and not the one hidden by another program
    world.screen.do("click", {"x": 200, "y": 100, "target": "a blue icon"})
    assert world.done[1] == ("click", 80, 20, 1, False)  # no such name, so the place counts


def test_reads_names_states_and_text(world):
    begin(world)
    world.named = [button("Zobrazení", 10, 10, "TabItemControl", selection=NS(IsSelected=True)), button("Mřížka", 40, 10, "CheckBoxControl",
                   toggle=NS(ToggleState=0)), button("Tučné", 70, 10, toggle=NS(ToggleState=1)), button("Zavřít", 100, 10), button("Zavřít", 130, 10),
                   button("", 5, 40), button("Skryté", 5, 60, hidden=True), button("Vypnuté", 5, 80, enabled=False),
                   button("O řádek dolů", 5, 85), button("Název", 5, 88, "EditControl", value=NS(Value="Hudba", IsReadOnly=True)),
                   button("Soubor:", 10, 95, "ComboBoxControl"), button("Soubor:", 10, 95, "EditControl", value=NS(Value="*.txt", IsReadOnly=False)),
                   button("Jméno", 10, 90, "EditControl", value=NS(Value="Petr", IsReadOnly=False)), button("", 40, 90, "EditControl"),
                   button("Heslo", 70, 90, "EditControl", password=True, value=NS(Value="tajne", IsReadOnly=False)),
                   button("Zavřít", 102, 12, "TextControl"), button("\ue700", 200, 200, "TextControl"),
                   button("Stránka  1", 10, 120, "TextControl"), button("Stránka 1", 40, 120, "TextControl"), button("Pane", 0, 0, "PaneControl")]
    window, failed = world.screen.read()
    assert not failed and window.things.splitlines() == [
        "tab: Zobrazení (selected)", "switch: Mřížka (off)", "button: Tučné (on)", "button: Zavřít", "button: Zavřít (2)",
        "field: Soubor: (contains “*.txt”)", "field: Jméno (contains “Petr”)", "field: text field (empty)", "field: Heslo (password)"]
    assert window.fields == ["Soubor:", "Jméno", "text field"] and window.text == "Hudba\nStránka 1" and window.title == "Okno"
    assert "tajne" not in str(window)


def test_the_text_of_a_document_is_given_as_text(world):
    begin(world)
    page = button("Textový editor", 0, 0, "EditControl", value=NS(Value="slovo " * 400, IsReadOnly=False))
    page.BoundingRectangle.height = lambda: 300
    world.named = [page, button("Stav", 0, 5, "TextControl")]
    window = world.screen.read()[0]
    assert window.things == "field: Textový editor (contains the text below)" and window.fields == ["Textový editor"]
    assert window.text.startswith("slovo slovo") and window.text.endswith("Stav") and 1400 < len(window.text) < 1600


def test_a_question_changes_nothing():
    window = module.Window(["Soubor", "Uložit", "Zprávy", "Text"], ["Text"], "menu: Soubor\nbutton: Uložit\ntab: Zprávy (selected)\nfield: Text", "Ahoj")

    def offered(request):
        asked, screen = [], FakeScreen()
        screen.window = window
        Eyes(screen, lambda system, now, schema, picture: asked.append((now, schema)) or {"step": "fail", "text": "x"}).work(
            "App", "read it", request=request)
        steps = {step for f in asked[0][1]["anyOf"] for step in f["properties"]["step"]["enum"]}
        return steps, "only asks a question" in asked[0][0], str(asked[0][1])
    for question in ("Co je napsané v otevřeném poznámkovém bloku?", "What is in the open window?", "Hej Burdysi, kolik tam mám zpráv?",
                     "Is the grid on?", "Přečti mi to okno", "Can you read this page and tell me the price?", "Jaké karty jsou otevřené a co na nich je?"):
        steps, told, schema = offered(question)
        assert told and not steps & {"type", "key", "drag", "double_click"} and "Zprávy" in schema and "Uložit" not in schema, question
    for order in ("Zapni mřížku", "Can you turn on the grid?", "Přečti to a pak to zavři", "What does it say? Read it and save it", "", "Do okna napiš ahoj"):
        steps, told, _ = offered(order)
        assert not told and {"type", "key"} <= steps, order


def test_a_picture_is_offered_first_only_for_goals_about_seeing():
    def offered(goal, window=FakeScreen.window):
        asked, screen = [], FakeScreen()
        screen.window = window
        Eyes(screen, lambda system, request, schema, picture: asked.append(str(schema)) or {"step": "fail", "text": "x"}).work("App", goal)
        return "'look'" in asked[0]
    assert offered("Co je na obrázku?") and offered("What do you see?") and not offered("Přečti text") and not offered("Turn on the grid")
    assert offered("Přečti text", FakeScreen.window._replace(text=""))


def test_a_long_list_keeps_what_fits_the_goal(world):
    begin(world)
    world.named = [*(button(f"Odkaz číslo {i}", 5, 5, "HyperlinkControl") for i in range(300)), button("Mřížka", 40, 10)]
    names = world.screen.read("zapnout mřížku")[0].names
    assert names[0] == "Mřížka" and len(names) == module.MOST_NAMES


def test_an_open_dialog_hides_the_window_behind_it(world):
    begin(world)
    asked = []
    world.popups, world.windows.enabled = [DIALOG], False
    module.auto.ControlFromHandle = lambda handle: asked.append(handle) or NS(Name="Uložit jako")
    assert world.screen.read()[0].title == "Uložit jako" and asked == [DIALOG]


def test_clicks_by_name(world):
    begin(world)
    world.named = [button("Zavřít", 10, 10), button("Mřížka", 60, 80), button("Smazat", 100, 80), button("Cizí", 300, 80)]
    world.screen.read()
    world.label = "Mřížka"
    assert world.screen.do("click", {"target": "Mřížka"}) == ("Clicked “Mřížka”.", False) and world.done == [("click", 70, 85, 1, False)]
    world.named[1] = button("Mřížka", 60, 20)  # it moved, which shows because something else is there now
    world.label = "Něco jiného"
    world.screen.do("click", {"target": "Mřížka"})
    assert world.done[1] == ("click", 70, 25, 1, False)
    for name in ("Cizí", "Není tu", ""):  # hidden by another program, or not in the list
        assert "cannot be clicked" in world.screen.do("click", {"target": name})[0]
    world.answer, world.label = False, ""  # Windows does not say what is there, but the list does
    assert "said no" in world.screen.do("click", {"target": "Smazat"})[0] and "Smazat" in world.asked[-1] and len(world.done) == 2


def test_types_into_a_field_by_name(world):
    begin(world)
    big = button("Dokument", 60, 80, "EditControl")
    big.BoundingRectangle = NS(left=60, top=80, right=160, bottom=180, width=lambda: 100, height=lambda: 100)
    world.named = [button("Jméno", 10, 10, "EditControl"), big]
    world.screen.read()
    world.focus.Name = world.label = "Dokument"
    world.screen.do("type", {"target": "Dokument", "text": "a"})
    assert world.done == [("char", "a")]  # already there, so the cursor and the text stay as they are
    world.label = "Jméno"
    world.screen.do("type", {"target": "Jméno", "text": "b"})
    assert world.done[1:] == [("click", 20, 15, 1, False), ("key", 0x11), ("key", 0x41), ("char", "b")]  # replaces the line


@pytest.mark.parametrize("label", ["Send", "Odeslat", "Smazat vše", "Koupit teď", "Install now", "Don't save", "Neukládat", "setup.exe"])
def test_risky_buttons_ask_again(world, label):
    begin(world)
    world.label, world.answer = label, False
    out, failed = world.screen.do("click", {"x": 5, "y": 5})
    assert failed and "said no" in out and label in world.asked[0] and world.done == []
    world.answer = True
    assert not world.screen.do("click", {"x": 5, "y": 5})[1]
    assert len(world.asked) == 2 and len(world.done) == 1


def test_an_icon_without_a_name_is_judged_by_its_description(world):
    begin(world)
    world.screen.do("click", {"x": 5, "y": 5, "target": "Send button"})
    assert len(world.asked) == 1 and "Send button" in world.asked[0]


@pytest.mark.parametrize("label", ["File", "Soubor", "Uložit", "Search", "Runes", "Border", "Buyers guide", "Payment history"])
def test_ordinary_buttons_do_not_ask(world, label):
    begin(world)
    world.label = label
    assert not world.screen.do("click", {"x": 5, "y": 5})[1]
    assert world.asked == []


def test_yes_asks_only_if_the_dialog_is_risky(world):
    begin(world)
    world.popups, world.label = [DIALOG], "Ano"
    world.texts = ["Soubor již existuje. Chcete jej nahradit?"]
    world.screen.do("click", {"x": 5, "y": 5})
    assert len(world.asked) == 1 and "nahradit" in world.asked[0]
    world.texts = ["Otevřít poslední stránky?"]
    world.screen.do("click", {"x": 5, "y": 5})
    assert len(world.asked) == 1


def test_passwords_are_refused(world):
    begin(world)
    world.focus.IsPassword = True
    assert "password" in world.screen.do("type", {"text": "x"})[0]
    assert "password" in world.screen.do("key", {"text": "a"})[0]
    assert world.done == []


def test_enter_can_send_so_it_asks_in_browsers_and_chats(world):
    begin(world)
    world.screen.exe = "chrome.exe"
    world.screen.do("type", {"text": "hello Petr"})
    world.screen.do("key", {"text": "Return"})
    assert len(world.asked) == 1 and "hello Petr" in world.asked[0]
    world.focus.Name = "Hledat na webu"
    world.screen.do("type", {"text": "weather"})
    world.screen.do("key", {"text": "Return"})
    assert len(world.asked) == 1  # the user's own words in a search field
    world.screen.do("type", {"text": "secret plans"})
    world.screen.do("key", {"text": "Return"})
    assert len(world.asked) == 2  # words from somewhere else


def test_discord_and_explorer_stay_off_limits(world):
    begin(world)
    world.screen.exe = "discord.exe"
    assert "send_discord_message" in world.screen.do("type", {"text": "hi"})[0]
    assert "send_discord_message" in world.screen.do("key", {"text": "Return"})[0]
    world.exe = "explorer.exe"
    assert world.screen.begin("App")[1] and world.done == []


@pytest.mark.parametrize("keys", ["super+r", "ctrl+alt+delete", "ctrl+shift+esc", "alt+tab", "f9", "f10", "ctrl", ""])
def test_system_keys_are_refused(world, keys):
    begin(world)
    out, failed = world.screen.do("key", {"text": keys})
    assert failed and world.done == [], out


def test_stop_key_stops_typing(world):
    begin(world)
    HALT.set()
    assert world.screen.do("type", {"text": "hello"}) == ("Stopped: the user pressed stop.", True)
    assert world.done == []


def test_typing_stops_when_another_program_comes_to_the_front(world):
    begin(world)

    def send(ch):
        world.done.append(ch)
        world.windows.front = OTHER
    module.auto.SendUnicodeChar = send
    out, failed = world.screen.do("type", {"text": "hello"})
    assert failed and "Another window" in out and world.done == ["h"]


def test_only_allowed_programs_go_on_after_looking_at_the_screen():
    asked = []
    allow = Permission(lambda q: asked.append(q) or True)
    allow.start("task")
    assert allow("Use A?", inside=1) and len(asked) == 1
    allow.saw_screen = True
    assert allow("Click in A?", inside=1) and len(asked) == 1
    assert allow("Click in B?", inside=2) and len(asked) == 2
    assert allow("Open C?") and len(asked) == 3
    allow.read_document = True
    assert allow("Click in A?", inside=1) and len(asked) == 4


def test_png_is_a_real_picture():
    image = np.random.default_rng(0).integers(0, 255, (7, 5, 3), "uint8")
    assert (pixels(module.png(image)) == image).all()


# ---- the step-by-step work ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr("burdys.eyes.WAITS", (0, 0, 0, 0))


class FakeScreen:
    app = "App"
    window = module.Window(["Soubor", "Uložit", "Jméno"], ["Jméno"], "menu: Soubor\nbutton: Uložit\nfield: Jméno (empty)", "Vítejte")

    def read(self, goal): return self.window, False

    def __init__(self, moving=True):
        self.moving, self.looks, self.done = moving, 0, []

    def begin(self, app, goal): return "Ready", False

    def look(self):
        self.looks += 1
        return (b"picture %d" % self.looks if self.moving else b"same"), False

    def do(self, name, args):
        self.done.append(name)
        return "Clicked there.", False


def test_works_until_the_goal_is_reached():
    requests, plan = [], [{"step": "click", "target": "Soubor"}, {"step": "done", "text": "Uloženo."}]
    screen, told = FakeScreen(), []
    eyes = Eyes(screen, lambda system, request, schema, picture: requests.append((system, request, picture)) or plan.pop(0))
    assert eyes.work("App", "save it", "Czech", told.append) == "In App: Uloženo."
    assert screen.done == ["click"] and told == ["Clicked there."]
    assert "Czech" in requests[0][0] and all(t in requests[0][1] for t in ("save it", "none", "button: Uložit", "Vítejte"))
    assert "1. click “Soubor”: Clicked there." in requests[1][1] and requests[1][2] is None  # no picture: names are quicker


def test_takes_a_picture_only_when_names_are_not_enough():
    pictures, plan = [], [{"step": "look"}, {"step": "click", "target": "a red ball", "x": 1, "y": 2}, {"step": "done", "text": "x"}]
    eyes = Eyes(FakeScreen(), lambda system, request, schema, picture: pictures.append(picture) or plan.pop(0))
    assert eyes.work("App", "what is on the photo?") == "In App: x" and pictures == [None, b"picture 2", None]
    screen, pictures, plan = FakeScreen(), [], [{"step": "done", "text": "x"}]
    screen.window = module.Window([], [], "", "")  # a game, for example
    assert Eyes(screen, lambda *a: pictures.append(a[3]) or plan.pop(0)).work("App", "what is this?") == "In App: x"
    assert pictures == [b"picture 4"]  # it waited for names first


def test_tells_what_a_step_changed_and_needs_no_picture_for_that():
    asked, plan = [], [{"step": "click", "target": "Mřížka"}, {"step": "done", "text": "Zapnuto."}]
    screen = FakeScreen()
    off, on = (module.Window(["Mřížka", "Uložit", "Zpět"], [], f"switch: Mřížka ({state})\nbutton: Uložit\nbutton: Zpět", "") for state in ("off", "on"))
    screen.read = lambda goal: (on if screen.done else off, False)
    eyes = Eyes(screen, lambda system, request, schema, picture: asked.append((request, str(schema))) or plan.pop(0))
    assert eyes.work("App", "Zapni mřížku") == "In App: Zapnuto."
    assert "The window now shows: switch: Mřížka (on)." in asked[1][0]
    assert "'look'" in asked[0][1] and "'look'" not in asked[1][1]


def test_done_before_the_first_step_is_questioned_once():
    requests, plan = [], [{"step": "done", "text": "Mřížka je zapnutá."}, {"step": "click", "target": "Uložit"}, {"step": "done", "text": "Zapnuto."}]
    screen = FakeScreen()
    eyes = Eyes(screen, lambda system, request, schema, picture: requests.append(request) or plan.pop(0))
    assert eyes.work("App", "Zapni mřížku") == "In App: Zapnuto." and screen.done == ["click"] and "nothing yet" in requests[1]
    plan[:] = [{"step": "done", "text": "Venku je 5 stupňů."}]
    assert eyes.work("App", "Jaké je počasí?") == "In App: Venku je 5 stupňů."  # a question needs no step


def test_the_ai_hears_when_another_window_is_in_front():
    screen, seen = FakeScreen(), []
    first = screen.read("")[0]._replace(title="Bez názvu")
    states = [first, first._replace(title="Uložit jako"), first._replace(title="Uložit jako"), first._replace(title="pokus")]
    screen.read = lambda goal="": (states.pop(0), False)

    def think(system, request, schema, picture):
        seen.append(request)
        return {"step": "key", "text": "ctrl+s"} if states else {"step": "done", "text": "x"}
    assert Eyes(screen, think).work("App", "save it") == "In App: x"
    assert "Now in front" not in seen[0] and seen[1].count("Now in front: “Uložit jako”.") == 1
    assert seen[3].count("Now in front") == 2 and "Now in front: “pokus”." in seen[3]


def test_a_window_gets_time_to_fill_up():
    screen, seen = FakeScreen(), []
    ready = screen.read("")[0]
    states = [ready, ready._replace(names=["Systém"], things="menu: Systém"), ready]  # the second is a dialog that just opened
    screen.read = lambda goal="": (states.pop(0) if len(states) > 1 else states[0], False)

    def think(system, request, schema, picture):
        seen.append(picture)
        return {"step": "key", "text": "ctrl+s"} if len(seen) == 1 else {"step": "done", "text": "x"}
    assert Eyes(screen, think).work("App", "save it") == "In App: x"
    assert seen == [None, None]  # no slow picture was needed


def test_new_text_is_told_and_the_same_text_is_not_typed_forever():
    screen, seen = FakeScreen(), []
    states = {0: "Zobrazuje se 0", 1: "Výraz je 12 × 12=\nZobrazuje se 144"}
    screen.read = lambda goal="": (screen.window._replace(text=states[min(1, len(screen.done))]), False)

    def think(system, request, schema, picture):
        seen.append(request)
        return {"step": "type", "text": "12*12="}
    result = Eyes(screen, think).work("Calculator", "work out 12 times 12")
    assert "New text in the window: Výraz je 12 × 12=; Zobrazuje se 144." in seen[1]
    assert screen.done == ["type", "type"] and "not done again" in seen[3] and result.startswith("Error: I got stuck") and len(seen) == 5


def test_the_same_click_is_not_repeated_forever():
    offered = []

    def think(system, request, schema, picture):
        names = [f["properties"]["target"]["enum"] for f in schema["anyOf"] if "click" in f["properties"]["step"]["enum"]][0]
        offered.append(names)
        return {"step": "click", "target": names[0]} if len(offered) < 5 else {"step": "done", "text": "x"}
    assert Eyes(FakeScreen(), think).work("App", "x") == "In App: x"
    assert offered[2][0] == "Soubor" and offered[3] == ["Uložit", "Jméno"]


def test_only_possible_steps_are_offered():
    def offered(window, picture=False):
        return {s: f["properties"] for f in forms(window, picture)["anyOf"] for s in f["properties"]["step"]["enum"]}
    names = offered(FakeScreen.window)
    assert names["click"]["target"]["enum"] == ["Soubor", "Uložit", "Jméno"] and names["type"]["target"]["enum"] == ["Jméno"]
    assert "look" in names and "drag" not in names and "x" not in names["click"]
    empty = offered(module.Window([], [], "", ""))
    assert "click" not in empty and "target" not in empty["type"]
    seen = offered(FakeScreen.window, True)
    assert "look" not in seen and {"x", "y"} <= set(seen["click"]) and "x2" in seen["drag"]


def test_gives_up_when_nothing_changes_or_it_takes_too_long():
    click = {"see": "x", "step": "click", "x": 1, "y": 2}
    screen = FakeScreen(moving=False)
    assert "stuck" in Eyes(screen, lambda *a: click).work("App", "x") and len(screen.done) == 3
    screen = FakeScreen()
    assert "too many steps" in Eyes(screen, lambda *a: {**click, "x": len(screen.done)}).work("App", "x") and len(screen.done) == STEPS
    screen = FakeScreen()
    assert "stuck" in Eyes(screen, lambda *a: click).work("App", "x") and len(screen.done) == 10  # always the same place


def test_stop_key_ends_the_work():
    screen = FakeScreen()

    def think(*a):
        HALT.set()
        return {"see": "x", "step": "click", "x": 1, "y": 2}
    HALT.clear()
    assert Eyes(screen, think).work("App", "x").startswith("Stopped") and screen.done == []
    HALT.clear()


def test_answer_inside_other_words_is_found():
    assert as_json('```json\n{"see": "a {b}", "step": "done"}\n```') == {"see": "a {b}", "step": "done"}
