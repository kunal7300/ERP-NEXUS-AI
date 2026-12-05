import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from .seed import baseline_state


class MissingSnapshot(KeyError):
    pass


class Store:
    def __init__(self, path: Path):
        self.path = path

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS states (id TEXT PRIMARY KEY, original TEXT NOT NULL, current TEXT NOT NULL)"
            )
            seed = json.dumps(baseline_state())
            db.execute("INSERT OR IGNORE INTO states VALUES ('baseline', ?, ?)", (seed, seed))

    def snapshot(self):
        identifier = str(uuid4())
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT INTO states SELECT ?, current, current FROM states WHERE id='baseline'",
                (identifier,),
            )
        return identifier

    def read(self, identifier="baseline"):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT current FROM states WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise MissingSnapshot(identifier)
        return json.loads(row[0])

    def update(self, identifier, mutate):
        if identifier == "baseline":
            raise MissingSnapshot(identifier)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT original,current FROM states WHERE id=?", (identifier,)
            ).fetchone()
            if row is None:
                raise MissingSnapshot(identifier)
            original, current = map(json.loads, row)
            result = mutate(current, original)
            result["version"] = current["version"] + 1
            db.execute("UPDATE states SET current=? WHERE id=?", (json.dumps(result), identifier))
            return result
