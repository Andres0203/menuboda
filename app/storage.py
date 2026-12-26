"""Persistencia SQLite. Solo SQL; las reglas viven en domain.py y service.py."""
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_request_id TEXT NOT NULL UNIQUE,
    fingerprint TEXT NOT NULL,
    guest_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('queued','preparing','served','cancelled')),
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_order ON orders(status) WHERE status = 'preparing';
CREATE TABLE IF NOT EXISTS order_items (
    order_id INTEGER NOT NULL REFERENCES orders(id),
    cocktail_id TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    prepared INTEGER NOT NULL DEFAULT 0 CHECK (prepared >= 0 AND prepared <= quantity),
    position INTEGER NOT NULL,
    PRIMARY KEY (order_id, cocktail_id)
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Storage:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript(SCHEMA)
            connection.execute("INSERT OR IGNORE INTO meta VALUES ('revision', '0')")
            connection.execute("INSERT OR IGNORE INTO meta VALUES ('epoch', ?)", (uuid.uuid4().hex,))
        finally:
            connection.close()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        # El commit no retorna hasta que los datos están en disco (fullfsync es para macOS).
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("PRAGMA fullfsync=ON")
        return connection

    @contextmanager
    def transaction(self, write: bool = True):
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield connection
                connection.execute("COMMIT")
            except BaseException:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise
        finally:
            connection.close()


def meta(tx, key: str) -> str:
    return tx.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()[0]


def bump_revision(tx) -> None:
    tx.execute("UPDATE meta SET value = CAST(value AS INTEGER) + 1 WHERE key = 'revision'")


def _with_items(tx, rows) -> list:
    orders = [dict(row) for row in rows]
    by_id = {order["id"]: order for order in orders}
    for order in orders:
        del order["fingerprint"], order["client_request_id"]
        order["items"] = []
    if orders:
        marks = ",".join("?" * len(by_id))
        for row in tx.execute(
            f"SELECT * FROM order_items WHERE order_id IN ({marks}) ORDER BY position", list(by_id)
        ):
            by_id[row["order_id"]]["items"].append(
                {"cocktail_id": row["cocktail_id"], "quantity": row["quantity"], "prepared": row["prepared"]}
            )
    return orders


def all_orders(tx) -> list:
    return _with_items(tx, tx.execute("SELECT * FROM orders ORDER BY id").fetchall())


def get_order(tx, order_id: int):
    found = _with_items(tx, tx.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchall())
    return found[0] if found else None


def find_request(tx, client_request_id: str):
    return tx.execute(
        "SELECT id, fingerprint FROM orders WHERE client_request_id = ?", (client_request_id,)
    ).fetchone()


def insert_order(tx, client_request_id: str, fingerprint: str, guest_name: str, items: list) -> int:
    stamp = now()
    cursor = tx.execute(
        "INSERT INTO orders (client_request_id, fingerprint, guest_name, status, created_at, updated_at)"
        " VALUES (?, ?, ?, 'queued', ?, ?)",
        (client_request_id, fingerprint, guest_name, stamp, stamp),
    )
    replace_items(tx, cursor.lastrowid, items)
    return cursor.lastrowid


def replace_items(tx, order_id: int, items: list) -> None:
    tx.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
    tx.executemany(
        "INSERT INTO order_items (order_id, cocktail_id, quantity, prepared, position) VALUES (?, ?, ?, ?, ?)",
        [(order_id, i["cocktail_id"], i["quantity"], i.get("prepared", 0), n) for n, i in enumerate(items)],
    )


def update_order(tx, order_id: int, **fields) -> None:
    """Actualiza columnas (nombres fijos del código) y avanza la versión del pedido."""
    fields["updated_at"] = now()
    assignments = ", ".join(f"{name} = ?" for name in fields)
    tx.execute(
        f"UPDATE orders SET {assignments}, version = version + 1 WHERE id = ?",
        (*fields.values(), order_id),
    )


def set_prepared(tx, order_id: int, cocktail_id: str, prepared: int) -> None:
    tx.execute(
        "UPDATE order_items SET prepared = ? WHERE order_id = ? AND cocktail_id = ?",
        (prepared, order_id, cocktail_id),
    )


def promote_next(tx) -> bool:
    """Si no hay comanda activa, activa la más antigua en cola."""
    if tx.execute("SELECT 1 FROM orders WHERE status = 'preparing'").fetchone():
        return False
    row = tx.execute("SELECT id FROM orders WHERE status = 'queued' ORDER BY id LIMIT 1").fetchone()
    if not row:
        return False
    update_order(tx, row["id"], status="preparing")
    return True
