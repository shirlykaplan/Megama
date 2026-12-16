"""
ניהול בסיס הנתונים (SQLite) עבור שרת מעקב הלמידה.
טבלאות: clients, sessions, tasks
"""

import sqlite3
import hashlib
import secrets
from contextlib import contextmanager

DB_PATH = "learning_tracker.db"


def _hash_password(password: str, salt: str) -> str:
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                subject TEXT NOT NULL,
                duration_minutes INTEGER NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (client_id) REFERENCES clients(id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                description TEXT NOT NULL,
                is_completed INTEGER DEFAULT 0,
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
        """)


def create_client(username: str, password: str) -> int:
    salt = secrets.token_hex(16)
    password_hash = _hash_password(password, salt)
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO clients (username, password_hash, salt) VALUES (?, ?, ?)",
            (username, password_hash, salt),
        )
        return cursor.lastrowid


def authenticate_client(username: str, password: str):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM clients WHERE username = ?", (username,)
        ).fetchone()
        if row is None:
            return None
        if _hash_password(password, row["salt"]) != row["password_hash"]:
            return None
        return row["id"]


def create_session(client_id: int, subject: str, duration_minutes: int) -> int:
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO sessions (client_id, subject, duration_minutes) VALUES (?, ?, ?)",
            (client_id, subject, duration_minutes),
        )
        return cursor.lastrowid


def add_tasks(session_id: int, task_descriptions: list[str]):
    with get_connection() as conn:
        conn.executemany(
            "INSERT INTO tasks (session_id, description) VALUES (?, ?)",
            [(session_id, desc) for desc in task_descriptions],
        )


def complete_task(task_id: int):
    with get_connection() as conn:
        conn.execute("UPDATE tasks SET is_completed = 1 WHERE id = ?", (task_id,))


def get_last_session(client_id: int):
    with get_connection() as conn:
        session = conn.execute(
            "SELECT * FROM sessions WHERE client_id = ? ORDER BY created_at DESC LIMIT 1",
            (client_id,),
        ).fetchone()
        if session is None:
            return None, []
        tasks = conn.execute(
            "SELECT * FROM tasks WHERE session_id = ?", (session["id"],)
        ).fetchall()
        return session, tasks


def get_pending_tasks(client_id: int):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT tasks.id, tasks.description, sessions.subject
            FROM tasks
            JOIN sessions ON tasks.session_id = sessions.id
            WHERE sessions.client_id = ? AND tasks.is_completed = 0
            ORDER BY tasks.id
            """,
            (client_id,),
        ).fetchall()
        return rows
