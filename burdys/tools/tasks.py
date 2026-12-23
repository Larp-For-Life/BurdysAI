from datetime import datetime

from ..db import now

KINDS = ("todo", "reminder", "note", "event")


class Tasks:
    def __init__(self, db):
        self.db = db

    def add(self, kind, title, due="", details=""):
        if kind not in KINDS:
            return f"Error: kind must be one of {', '.join(KINDS)}."
        title = (title or "").strip()
        if not title:
            return "Error: a title is required."
        when = None
        if due:
            try:
                parsed = datetime.fromisoformat(due)
                if parsed.tzinfo:
                    parsed = parsed.astimezone().replace(tzinfo=None)
            except ValueError:
                return "Error: due must look like 2026-01-31T10:00."
            if kind == "reminder" and parsed < datetime.now():
                return f"Error: {due} is in the past. Ask the user which time they mean."
            when = parsed.isoformat(timespec="seconds")
        elif kind == "reminder":
            return "Error: a reminder needs a time. If the user said one, call add_item again with due. Otherwise ask when."
        item = self.db.run(
            "INSERT INTO items(kind, title, details, due, created) VALUES(?,?,?,?,?)",
            (kind, title, details or "", when, now()))
        return f"Saved {kind} #{item}: {title}" + (f", due {when}" if when else "")

    def items(self, include_done=False):
        where = "" if include_done else "WHERE done=0"
        return self.db.rows(f"SELECT * FROM items {where} ORDER BY due IS NULL, due, id")

    def list_text(self):
        rows = self.items()
        if not rows:
            return "Nothing is saved."
        return "\n".join(
            f"#{r['id']} [{r['kind']}] {r['title']}"
            + (f" | due {r['due']}" if r["due"] else "")
            + (f" | {r['details']}" if r["details"] else "") for r in rows)

    def complete(self, item_id):
        try:
            item_id = int(item_id)
        except (TypeError, ValueError):
            return "Error: item_id must be a number from list_items."
        rows = self.db.rows("SELECT title FROM items WHERE id=? AND done=0", (item_id,))
        if not rows:
            return f"Error: there is no open item #{item_id}."
        self.db.run("UPDATE items SET done=1 WHERE id=?", (item_id,))
        return f"Completed #{item_id}: {rows[0]['title']}"

    def take_due(self):
        """Reminders that are due and not yet announced, including ones missed while closed."""
        rows = self.db.rows(
            "SELECT * FROM items WHERE kind='reminder' AND done=0 AND notified=0 AND due<=? ORDER BY due",
            (now(),))
        for r in rows:
            self.db.run("UPDATE items SET notified=1 WHERE id=?", (r["id"],))
        return rows
