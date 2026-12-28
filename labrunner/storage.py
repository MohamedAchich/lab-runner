"""Stores measurements in SQLite and exports them to CSV."""
from __future__ import annotations

import csv
import sqlite3
from dataclasses import asdict, fields
from pathlib import Path

from .runner import Measurement

COLS = [f.name for f in fields(Measurement)]


class ResultStore:
    def __init__(self, path: str | Path = "results.db"):
        self.db = sqlite3.connect(str(path))
        self.db.execute(f"CREATE TABLE IF NOT EXISTS measurements ({', '.join(COLS)})")

    def add(self, m: Measurement) -> None:
        self.db.execute(f"INSERT INTO measurements VALUES ({', '.join('?' * len(COLS))})", tuple(asdict(m).values()))
        self.db.commit()

    def query(self, run: str) -> list[dict]:
        cur = self.db.execute("SELECT * FROM measurements WHERE run = ? ORDER BY step, repeat", (run,))
        return [dict(zip(COLS, row)) for row in cur.fetchall()]

    def export_csv(self, run: str, path: str | Path) -> int:
        rows = self.query(run)
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            w.writerows(rows)
        return len(rows)

    def close(self) -> None:
        self.db.close()
