import sqlite3
import threading
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY, chat INTEGER, role TEXT, content TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS items(
  id INTEGER PRIMARY KEY, kind TEXT, title TEXT, details TEXT DEFAULT '',
  due TEXT, done INTEGER DEFAULT 0, notified INTEGER DEFAULT 0, created TEXT);
CREATE TABLE IF NOT EXISTS settings(name TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS files(name TEXT PRIMARY KEY, stamp TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(
  text, source UNINDEXED, tokenize="unicode61 remove_diacritics 2");
"""


def now():
    return datetime.now().isoformat(timespec="seconds")


class DB:
    """One connection shared by the window, AI and reminder threads."""

    def __init__(self, path):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(path, check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock, self._con:
            self._con.executescript(SCHEMA)

    def run(self, sql, args=()):
        with self._lock, self._con:
            return self._con.execute(sql, args).lastrowid

    def rows(self, sql, args=()):
        with self._lock:
            return [dict(r) for r in self._con.execute(sql, args)]

    def current_chat(self):
        return self.rows("SELECT COALESCE(MAX(chat), 1) c FROM messages")[0]["c"]

    def add_message(self, chat, role, content):
        self.run("INSERT INTO messages(chat, role, content, created) VALUES(?,?,?,?)",
                 (chat, role, content, now()))

    def history(self, chat, limit=12):
        rows = self.rows("SELECT role, content FROM messages WHERE chat=? ORDER BY id DESC LIMIT ?",
                         (chat, limit))
        return rows[::-1]
