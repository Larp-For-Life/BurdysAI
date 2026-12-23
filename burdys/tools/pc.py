import ctypes
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import psutil

from ..config import fold

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Only plain documents and media open. Programs, scripts and shortcuts never do.
SAFE_FILES = set(".txt .md .pdf .docx .xlsx .pptx .odt .ods .csv .rtf .png .jpg .jpeg .gif .webp "
                 ".bmp .mp3 .wav .flac .ogg .mp4 .mkv .mov .avi".split())


ANY_FILE = set("file text document picture image drawing table it this soubor dokument obrazek kresba tabulka to".split())
FOLDERS = {"Desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641", "Documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
           "Downloads": "374DE290-123F-4565-9164-39C4925E467B", "Pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB"}


# How the user calls them, without accents. These words count more than what the AI chose.
SAID_FOLDERS = {"Desktop": r"\b(plochu|plose|plocha|plochy|desktop)\b", "Documents": r"\b(dokument(y|u|ech)|documents)\b",
                "Downloads": r"\b(stazen(ych|e|ymi|a)|downloads?)\b", "Pictures": r"\b(obrazk(u|ach)|pictures)\b"}


def user_folders():
    """Where the user's Desktop, Documents, Downloads and Pictures really are, because OneDrive may have moved them."""
    found = {}
    for name, key in FOLDERS.items():
        place = ctypes.c_wchar_p()
        if not ctypes.windll.shell32.SHGetKnownFolderPath(uuid.UUID(key).bytes_le, 0, None, ctypes.byref(place)):
            found[name] = Path(place.value)
        ctypes.windll.ole32.CoTaskMemFree(place)
    return found


def new_file(name, folder="", request=""):
    """The whole path for a file the user wants to save. Raises ValueError with the reason if it is not possible."""
    name = str(name or "").strip(' ."')
    named = [f for f, words in SAID_FOLDERS.items() if re.search(words, fold(request))]
    folder = named[0] if len(named) == 1 else folder
    said = re.search(rf'\b[a-z]:\\[^"<>|?*\n]*?{re.escape(name)}', request, re.I)  # the AI may leave out the folder
    path = said[0] if said else name
    if not re.match(r"[a-zA-Z]:\\", path):
        name = re.sub(r'[<>:"/\\|?*\s]+', " ", name).strip(" .")
        path = str(user_folders().get(folder or "Documents", Path.home()) / name) if name else ""
    p = Path(path)
    if not p.name or ":" in path[2:]:
        raise ValueError("Error: that is no file name. Ask the user what to call the file.")
    if re.fullmatch(r"\.[A-Za-z]\w{0,9}", p.suffix) and p.suffix.lower() not in SAFE_FILES:
        raise ValueError(f"Refused: files ending in {p.suffix} are not saved, only documents and pictures.")
    if not p.parent.is_dir():
        raise ValueError(f"Error: there is no folder {p.parent}.")
    return p


def said_name(name, request):
    """Whether the user said this file name, or the AI made it up."""
    words, said = (set(re.findall(r"[^\W_]+", fold(t))) for t in (Path(str(name)).stem, request))
    return bool(words - ANY_FILE) and words <= said


def start_apps():
    """Installed apps as {name: AppID}, from the Windows Start menu."""
    script = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
              "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True,
                         timeout=30, creationflags=NO_WINDOW).stdout.decode("utf-8", "replace")
    data = json.loads(out or "[]")
    data = data if isinstance(data, list) else [data]
    return {a["Name"]: a["AppID"] for a in data}


def launch_app(app_id):
    subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app_id}"])


class PC:
    """confirm is a Permission."""

    def __init__(self, config, confirm, apps=start_apps, launch=launch_app, open_path=None):
        self.approved = config["approved_apps"]
        known = user_folders()
        self.folders = [Path(known.get(f, f)).expanduser().resolve() for f in config["file_folders"]]
        self.confirm, self._load, self._launch = confirm, apps, launch
        self._open = open_path or os.startfile
        self._apps = None

    def _match(self, name):
        if self._apps is None:
            self._apps = self._load()
        wanted = {fold(name)}
        approved = False
        for app, aliases in self.approved.items():
            names = {fold(app), *map(fold, aliases)}
            if fold(name) in names:
                wanted, approved = names, True
        for app, app_id in self._apps.items():
            if fold(app) in wanted:
                return app, app_id, approved
        loose = [(a, i) for a, i in self._apps.items()
                 if fold(name) in fold(a) and "uninstall" not in fold(a) and "odinstal" not in fold(a)]
        if len(loose) == 1:
            return (*loose[0], False)
        return None, [a for a, _ in loose[:6]], False

    def open_app(self, name):
        if not (name or "").strip():
            return "Error: which app?"
        app, app_id, approved = self._match(name)
        if not app:
            return (f"Several apps match: {', '.join(app_id)}. Ask which one." if app_id
                    else f"No installed app is called {name}.")
        if (self.confirm.strict or not approved) and not self.confirm(f"Open the app “{app}”?"):
            return "The user said no. Nothing was opened."
        self._launch(app_id)
        return f"Opening {app}."

    def open_website(self, url, user_text=""):
        url = (url or "").strip()
        if "://" not in url:
            url = "https://" + url
        try:
            parts = urlsplit(url)
            host = parts.hostname or ""
        except ValueError:
            return "Error: that is not a valid address."
        if parts.scheme not in ("http", "https") or "." not in host or parts.username:
            return "Error: only normal web addresses can be opened."
        # Opens without asking only if the user named this site and it is just the home page.
        label = host.removeprefix("www.").split(".")[0]
        plain = parts.path in ("", "/") and not parts.query and not parts.fragment
        named = len(label) > 2 and fold(label) in fold(user_text).replace(" ", "")
        if (self.confirm.strict or not plain or not named) and not self.confirm(f"Open this website?\n{url}"):
            return "The user said no. Nothing was opened."
        self._open(url)
        return f"Opening {url}"

    def find_file(self, name):
        words = fold(name or "").split()
        if not words:
            return "Error: which file name?"
        hits, stop = [], time.monotonic() + 6
        for folder in self.folders:
            for base, dirs, files in os.walk(folder):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "AppData")]
                hits += [str(Path(base) / f) for f in files if all(w in fold(f) for w in words)]
                if len(hits) >= 10 or time.monotonic() > stop:
                    break
        hits = list(dict.fromkeys(hits))[:10]
        return "\n".join(hits) if hits else "No file with that name in Desktop, Documents or Downloads."

    def open_file(self, path):
        try:
            p = Path(path).expanduser().resolve()
        except (OSError, TypeError, ValueError):
            return "Error: that is not a valid path."
        if not any(p.is_relative_to(f) for f in self.folders):
            return "Refused: files can only be opened from Desktop, Documents and Downloads."
        if not p.is_file():
            return "Error: that file does not exist. Use find_file first."
        if p.suffix.lower() not in SAFE_FILES:
            return f"Refused: {p.suffix or 'this'} files are not allowed to be opened."
        if not self.confirm(f"Open this file?\n{p}"):
            return "The user said no. Nothing was opened."
        self._open(str(p))
        return f"Opening {p.name}"

    def status(self):
        mem, disk = psutil.virtual_memory(), shutil.disk_usage("C:\\")
        lines = [f"CPU {psutil.cpu_percent(0.3):.0f}%",
                 f"RAM {mem.percent:.0f}% used, {mem.available / 2**30:.1f} GB free",
                 f"Disk C: {disk.free / 2**30:.0f} GB free"]
        try:
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5, creationflags=NO_WINDOW).stdout
            use, used, total, temp = [x.strip() for x in out.strip().splitlines()[0].split(",")]
            lines.append(f"GPU {use}%, {used}/{total} MB memory, {temp} °C")
        except (OSError, ValueError, IndexError, subprocess.SubprocessError):
            pass
        return "\n".join(lines)
