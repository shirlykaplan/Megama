import hashlib
import hmac
import re
import secrets
import threading
from datetime import datetime

from ai_service import generate_study_plan
from constants import AES_KEY_HEX

USERNAME_RE = re.compile(r"^\w[\w.\-]{2,49}$")
MIN_PASSWORD_LENGTH = 6
PBKDF2_ROUNDS = 200_000
MAX_TASKS_PER_SESSION = 12


def hash_password(password: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ROUNDS)
    return digest.hex()


def hash_username(username: str) -> str:
    """The same name always gives the same hash (so it can be searched), and it needs the secret key."""
    return hmac.new(bytes.fromhex(AES_KEY_HEX), username.encode("utf-8"), hashlib.sha256).hexdigest()


def _fmt(value):
    return value.strftime("%d/%m/%Y %H:%M") if isinstance(value, datetime) else str(value)


class StudyService:
    """All the business logic of StudyFlow. It only talks to the database object it is given."""

    def __init__(self, db):
        self.db = db
        self.lock = threading.Lock()

    # ---------- accounts ----------

    def register(self, username, password):
        username = str(username or "").strip()
        password = str(password or "")
        if not USERNAME_RE.match(username):
            return {"ok": False, "error": "שם משתמש חייב להכיל 3-50 תווים (אותיות, ספרות, נקודה, מקף או קו תחתון)"}
        if len(password) < MIN_PASSWORD_LENGTH:
            return {"ok": False, "error": f"הסיסמה חייבת להכיל לפחות {MIN_PASSWORD_LENGTH} תווים"}

        with self.lock:
            if self.db.get_rows_with_value("clients", "username", hash_username(username)):
                return {"ok": False, "error": "שם המשתמש כבר תפוס"}
            salt = secrets.token_hex(16)
            client_id = self.db.next_id("clients", "client_id")
            self.db.insert_row(
                "clients",
                ["client_id", "client_ip", "client_port", "client_ddos_status",
                 "username", "password_hash", "salt", "created_at"],
                [client_id, "", 0, "OK", hash_username(username),hash_password(password, salt), salt, datetime.now()],
            )
        return {"ok": True, "client_id": client_id}

    def login(self, username, password, ip, port):
        username = str(username or "").strip()
        rows = self.db.get_rows_with_value("clients", "username", hash_username(username))
        fail = {"ok": False, "error": "שם משתמש או סיסמה שגויים"}
        if not rows:
            hash_password(str(password or ""), "0" * 32)
            return fail
        client = rows[0]
        candidate = hash_password(str(password or ""), client["salt"])
        if not hmac.compare_digest(candidate, client["password_hash"]):
            return fail

        client_id = client["client_id"]
        self.db.update_row("clients", "client_id", client_id,
                           ["client_ip", "client_port", "client_ddos_status"], [ip, port, "OK"])
        last = self._last_session(client_id)
        return {
            "ok": True,
            "client_id": client_id,
            "username": username,
            "last_session": last,
            "pending_tasks": [self._task_view(t) for t in self._pending_tasks(client_id)],
        }

    def set_ddos_status(self, client_id, status):
        self.db.update_row("clients", "client_id", client_id, ["client_ddos_status"], [status])

    # ---------- sessions and tasks ----------

    def _sessions_of(self, client_id):
        return sorted(self.db.get_rows_with_value("sessions", "client_id", client_id),
                      key=lambda s: s["session_id"])

    def _tasks_of(self, session_id):
        return sorted(self.db.get_rows_with_value("tasks", "session_id", session_id),
                      key=lambda t: t["task_id"])

    def _pending_tasks(self, client_id):
        pending = []
        for session in self._sessions_of(client_id):
            pending += [t for t in self._tasks_of(session["session_id"]) if not t["is_completed"]]
        return pending

    @staticmethod
    def _task_view(task):
        return {"task_id": task["task_id"], "description": task["description"],
                "is_completed": bool(task["is_completed"])}

    def _last_session(self, client_id):
        sessions = self._sessions_of(client_id)
        if not sessions:
            return None
        last = sessions[-1]
        tasks = self._tasks_of(last["session_id"])
        return {
            "subject": last["subject"],
            "created_at": _fmt(last["created_at"]),
            "completed": sum(1 for t in tasks if t["is_completed"]),
            "total": len(tasks),
        }

    def new_session(self, client_id, subject, duration):
        subject = str(subject or "").strip()
        if not subject or len(subject) > 100:
            return {"ok": False, "error": "נושא הלמידה חייב להכיל 1-100 תווים"}
        try:
            duration = int(duration)
        except (TypeError, ValueError):
            return {"ok": False, "error": "משך הסשן חייב להיות מספר דקות"}
        if not 5 <= duration <= 300:
            return {"ok": False, "error": "משך הסשן חייב להיות בין 5 ל-300 דקות"}

        pending = self._pending_tasks(client_id)
        plan = generate_study_plan(subject, duration, [t["description"] for t in pending])
        new_tasks = [str(t).strip()[:255] for t in plan.get("tasks", []) if str(t).strip()]
        new_tasks = new_tasks[:MAX_TASKS_PER_SESSION]

        with self.lock:
            session_id = self.db.next_id("sessions", "session_id")
            self.db.insert_row(
                "sessions",
                ["session_id", "client_id", "subject", "duration_minutes", "created_at"],
                [session_id, client_id, subject, duration, datetime.now()],
            )
            for task in pending:
                self.db.update_row("tasks", "task_id", task["task_id"], ["session_id"], [session_id])
            for description in new_tasks:
                task_id = self.db.next_id("tasks", "task_id")
                self.db.insert_row("tasks", ["task_id", "session_id", "description", "is_completed"],
                                   [task_id, session_id, description, 0])

        return {
            "ok": True,
            "session_id": session_id,
            "tasks": [self._task_view(t) for t in self._tasks_of(session_id)],
        }

    def complete_task(self, client_id, task_id):
        for session in self._sessions_of(client_id):
            for task in self._tasks_of(session["session_id"]):
                if task["task_id"] == task_id:
                    self.db.update_row("tasks", "task_id", task_id, ["is_completed"], [1])
                    return {"ok": True}
        return {"ok": False, "error": "המשימה לא נמצאה"}

    # ---------- views for the server window ----------

    def list_clients(self):
        return sorted(self.db.get_all_rows("clients"), key=lambda c: c["client_id"])

    def client_details(self, client_id):
        rows = self.db.get_rows_with_value("clients", "client_id", client_id)
        if not rows:
            return None
        client = rows[0]
        return {
            "client_id": client["client_id"],
            "username": client["username"],
            "ip": client["client_ip"] or "-",
            "port": client["client_port"] or "-",
            "ddos_status": client["client_ddos_status"],
            "created_at": _fmt(client["created_at"]),
            "sessions": len(self._sessions_of(client_id)),
        }

    def client_history(self, client_id):
        history = []
        for session in self._sessions_of(client_id):
            history.append({
                "subject": session["subject"],
                "duration": session["duration_minutes"],
                "created_at": _fmt(session["created_at"]),
                "tasks": [self._task_view(t) for t in self._tasks_of(session["session_id"])],
            })
        return history
