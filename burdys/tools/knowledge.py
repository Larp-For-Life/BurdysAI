import re
from pathlib import Path

from ..config import fold

TYPES = {".txt", ".md", ".pdf", ".docx"}
CHUNK = 900
STOP = set("the and for are what who how when where is of in to a an do does our we us "
           "jak kdy kde kdo co je jsou na ve do pro nebo jaky jaka jake nas nase mame".split())


def read_file(path):
    ext = path.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        return "\n\n".join(p.extract_text() or "" for p in PdfReader(path).pages)
    if ext == ".docx":
        from docx import Document
        doc = Document(str(path))
        rows = [" | ".join(c.text for c in r.cells) for t in doc.tables for r in t.rows]
        return "\n\n".join([p.text for p in doc.paragraphs] + rows)
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1250", errors="replace")


def split(text):
    out, cur = [], ""
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        while para:
            room = CHUNK - len(cur)
            if cur and len(para) > room:
                out.append(cur)
                cur = ""
                continue
            piece, para = para[:CHUNK], para[CHUNK:]
            cur = f"{cur}\n{piece}".strip()
    return out + [cur] if cur else out


class Knowledge:
    def __init__(self, db, folder):
        self.db, self.folder = db, Path(folder)
        self.folder.mkdir(exist_ok=True)

    def sync(self):
        """Index new and changed files, forget removed ones. Returns files that failed."""
        failed = []
        found = {}
        for p in self.folder.rglob("*"):
            if p.is_file() and p.suffix.lower() in TYPES:
                st = p.stat()
                found[p.relative_to(self.folder).as_posix()] = (p, f"{st.st_mtime_ns}:{st.st_size}")
        known = {r["name"]: r["stamp"] for r in self.db.rows("SELECT * FROM files")}
        for name in known.keys() - found.keys():
            self._forget(name)
        for name, (path, stamp) in found.items():
            if known.get(name) == stamp:
                continue
            try:
                parts = split(read_file(path))
            except Exception as e:
                failed.append(f"{name}: {e}")
                continue
            self._forget(name)
            for part in parts:
                self.db.run("INSERT INTO chunks(text, source) VALUES(?,?)", (part, name))
            self.db.run("INSERT INTO files(name, stamp) VALUES(?,?)", (name, stamp))
        return failed

    def _forget(self, name):
        self.db.run("DELETE FROM chunks WHERE source=?", (name,))
        self.db.run("DELETE FROM files WHERE name=?", (name,))

    def search(self, query, limit=4):
        words = [w for w in re.findall(r"\w+", fold(query)) if len(w) > 1 and w not in STOP]
        if not words:
            return []
        # Czech endings change a lot, so longer words match on their beginning.
        terms = [f'"{w[:max(4, len(w) - 2)]}"*' if len(w) > 4 else f'"{w}"*' for w in words]
        return self.db.rows(
            "SELECT text, source FROM chunks WHERE chunks MATCH ? ORDER BY bm25(chunks) LIMIT ?",
            (" OR ".join(terms), limit))

    def search_text(self, query):
        self.sync()
        hits = self.search(query)
        if not hits:
            return ("No company document says anything about this. If my question is about LFL, say that you could not find it and "
                    "do not guess. If it is a general question, answer it from what you know.")
        return "\n\n".join(f"[file: {h['source']}]\n{h['text']}" for h in hits)
