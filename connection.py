import json
import threading
import time
from collections import defaultdict, deque

from constants import (
    DDOS_BLOCK_AFTER as BLOCK_AFTER,
    DDOS_BLOCK_SECONDS as BLOCK_SECONDS,
    DDOS_SUSPECT_AFTER as SUSPECT_AFTER,
    DDOS_WINDOW_SECONDS as WINDOW_SECONDS,
)
from encrypt import Encryption


class DdosGuard:
    """Counts requests per IP in a sliding window and classifies the IP as OK / SUSPECTED / BLOCKED."""

    def __init__(self):
        self._hits = defaultdict(deque)
        self._blocked_until = {}
        self._lock = threading.Lock()

    def is_blocked(self, ip):
        with self._lock:
            return self._blocked_until.get(ip, 0) > time.time()

    def record(self, ip):
        now = time.time()
        with self._lock:
            if self._blocked_until.get(ip, 0) > now:
                return "BLOCKED"
            hits = self._hits[ip]
            hits.append(now)
            while hits and hits[0] < now - WINDOW_SECONDS:
                hits.popleft()
            if len(hits) >= BLOCK_AFTER:
                self._blocked_until[ip] = now + BLOCK_SECONDS
                hits.clear()
                return "BLOCKED"
            return "SUSPECTED" if len(hits) >= SUSPECT_AFTER else "OK"


def handle_connection(sock, addr, service, guard, log, on_clients_changed):
    """Serves one client until it disconnects. `log` and `on_clients_changed` are callbacks for the server window."""
    encryptor = Encryption()
    ip, port = addr[0], addr[1]
    client_id = None
    username = "?"
    current_status = "OK"

    def reply(payload):
        encryptor.send_encrypted_message(sock, json.dumps(payload, ensure_ascii=False))

    try:
        if guard.is_blocked(ip):
            log(f"חיבור נחסם מ-{ip} (עומס יתר)")
            return
        while True:
            raw = encryptor.receive_encrypted_message(sock)
            if not raw:
                break

            status = guard.record(ip)
            if status != current_status:
                current_status = status
                if client_id is not None:
                    service.set_ddos_status(client_id, status)
                    on_clients_changed()
                log(f"{username} ({ip}) - סטטוס עומס: {status}")
            if status == "BLOCKED":
                reply({"ok": False, "error": "יותר מדי בקשות. נסי שוב בעוד דקה."})
                break

            try:
                message = json.loads(raw)
                action = message.get("action")
            except (ValueError, AttributeError):
                reply({"ok": False, "error": "הודעה לא תקינה"})
                continue

            if action == "register":
                response = service.register(message.get("username"), message.get("password"))
                response.pop("client_id", None)
            elif action == "login":
                response = service.login(message.get("username"), message.get("password"), ip, port)
                if response["ok"]:
                    client_id = response.pop("client_id")
                    username = response["username"]
                    log(f"{username} התחבר/ה מ-{ip}:{port}")
                    on_clients_changed()
            elif action == "logout":
                reply({"ok": True})
                break
            elif client_id is None:
                response = {"ok": False, "error": "יש להתחבר קודם"}
            elif action == "new_session":
                response = service.new_session(client_id, message.get("subject"), message.get("duration"))
                if response["ok"]:
                    log(f"{username} יצר/ה סשן חדש ({len(response['tasks'])} משימות)")
            elif action == "complete_task":
                response = service.complete_task(client_id, message.get("task_id"))
            else:
                response = {"ok": False, "error": "פעולה לא מוכרת"}
            reply(response)
    except (ConnectionError, OSError):
        pass
    except Exception as exc:
        log(f"שגיאה בטיפול ב-{username} ({ip}): {exc}")
    finally:
        sock.close()
        if client_id is not None:
            log(f"{username} התנתק/ה")
