import os
import sqlite3
from pathlib import Path
from typing import Optional
from flask import g, current_app


SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def connect_db(db_path: str) -> sqlite3.Connection:
    """Create a configured SQLite connection with Row factory and foreign keys enabled."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=30.0, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


def get_db() -> sqlite3.Connection:
    """Get or create a per-request SQLite connection stored in Flask g."""
    if "db" not in g:
        g.db = connect_db(current_app.config["DATABASE_PATH"])
    return g.db


def close_db(e: Optional[BaseException] = None) -> None:
    """Close the per-request database connection."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_schema(db_path: str) -> None:
    """Initialize SQLite schema idempotently from schema.sql."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = connect_db(db_path)
    try:
        conn.executescript(schema_sql)
        conn.commit()
    finally:
        conn.close()


def get_store_settings(conn: sqlite3.Connection) -> dict[str, str]:
    """Return all key-value store settings as a dictionary."""
    rows = conn.execute("SELECT key, value FROM store_settings").fetchall()
    return {row["key"]: row["value"] for row in rows}


def log_audit(
    conn: sqlite3.Connection,
    actor_type: str,
    action: str,
    actor_id: str = "",
    target_type: str = "",
    target_id: str = "",
    details_json: str = "{}",
    ip_address: str = "",
) -> None:
    """Record an audit log event."""
    conn.execute(
        """
        INSERT INTO audit_logs (actor_type, actor_id, action, target_type, target_id, details_json, ip_address)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (actor_type, str(actor_id), action, target_type, str(target_id), details_json, ip_address),
    )
