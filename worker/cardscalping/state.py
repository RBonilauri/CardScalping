"""État local (SQLite) : produits déjà vus et sites amorcés."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .models import ProductSnapshot

_SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    key TEXT PRIMARY KEY,
    site_id TEXT NOT NULL,
    available INTEGER NOT NULL,
    price_cents INTEGER,
    last_bis_alert TEXT,
    last_seen TEXT
);
CREATE INDEX IF NOT EXISTS products_site ON products(site_id);
CREATE TABLE IF NOT EXISTS seeded (site_id TEXT PRIMARY KEY);
"""


@dataclass(frozen=True)
class StoredProduct:
    key: str
    available: bool
    price_cents: int | None
    last_back_in_stock_alert: datetime | None


class StateStore:
    def __init__(self, path: str | Path):
        self._db = sqlite3.connect(str(path))
        self._db.executescript(_SCHEMA)
        self._db.commit()

    def is_seeded(self, site_id: str) -> bool:
        row = self._db.execute("SELECT 1 FROM seeded WHERE site_id = ?", (site_id,)).fetchone()
        return row is not None

    def mark_seeded(self, site_id: str) -> None:
        self._db.execute("INSERT OR IGNORE INTO seeded(site_id) VALUES (?)", (site_id,))
        self._db.commit()

    def get(self, key: str) -> StoredProduct | None:
        row = self._db.execute(
            "SELECT key, available, price_cents, last_bis_alert FROM products WHERE key = ?", (key,)
        ).fetchone()
        if row is None:
            return None
        return StoredProduct(
            key=row[0],
            available=bool(row[1]),
            price_cents=row[2],
            last_back_in_stock_alert=datetime.fromisoformat(row[3]) if row[3] else None,
        )

    def keys_for_site(self, site_id: str) -> set[str]:
        rows = self._db.execute("SELECT key FROM products WHERE site_id = ?", (site_id,))
        return {r[0] for r in rows}

    def upsert(self, snap: ProductSnapshot, now: datetime) -> None:
        self._db.execute(
            """
            INSERT INTO products(key, site_id, available, price_cents, last_seen)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                available = excluded.available,
                price_cents = excluded.price_cents,
                last_seen = excluded.last_seen
            """,
            (snap.key, snap.site_id, int(snap.available), snap.price_cents, now.isoformat()),
        )
        self._db.commit()

    def set_available(self, key: str, available: bool) -> None:
        self._db.execute("UPDATE products SET available = ? WHERE key = ?", (int(available), key))
        self._db.commit()

    def set_back_in_stock_alert(self, key: str, at: datetime) -> None:
        self._db.execute("UPDATE products SET last_bis_alert = ? WHERE key = ?", (at.isoformat(), key))
        self._db.commit()

    def count_for_site(self, site_id: str) -> int:
        return self._db.execute("SELECT COUNT(*) FROM products WHERE site_id = ?", (site_id,)).fetchone()[0]
