"""בדיקת הלוגיקה מול מסד נתונים מדומה בזיכרון (בלי MySQL)."""

import os
import socket
import threading
import json

os.environ["GEMINI_API_KEY"] = ""  # the tests expect the default plan, not a real AI call

from connection import DdosGuard, handle_connection
from encrypt import Encryption
from service import StudyService


class FakeDB:
    def __init__(self):
        self.tables = {"clients": [], "sessions": [], "tasks": []}

    def get_all_rows(self, t):
        return [dict(r) for r in self.tables[t]]

    def get_rows_with_value(self, t, col, val):
        return [dict(r) for r in self.tables[t] if r[col] == val]

    def next_id(self, t, col):
        return max([r[col] for r in self.tables[t]], default=0) + 1

    def insert_row(self, t, cols, vals):
        self.tables[t].append(dict(zip(cols, vals)))

    def update_row(self, t, key, kval, cols, vals):
        for r in self.tables[t]:
            if r[key] == kval:
                r.update(dict(zip(cols, vals)))


def start_server(service, guard):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen()

    def loop():
        while True:
            try:
                s, a = srv.accept()
            except OSError:
                return
            threading.Thread(target=handle_connection,
                             args=(s, a, service, guard, lambda m: None, lambda: None), daemon=True).start()

    threading.Thread(target=loop, daemon=True).start()
    return srv


class Client:
    def __init__(self, port):
        self.enc = Encryption()
        self.sock = socket.create_connection(("127.0.0.1", port))

    def ask(self, **msg):
        self.enc.send_encrypted_message(self.sock, json.dumps(msg, ensure_ascii=False))
        return json.loads(self.enc.receive_encrypted_message(self.sock))


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        raise SystemExit(1)


db = FakeDB()
service = StudyService(db)
srv = start_server(service, DdosGuard())
port = srv.getsockname()[1]

c = Client(port)
check("action before login is rejected", not c.ask(action="new_session", subject="x", duration=30)["ok"])
check("short password rejected", not c.ask(action="register", username="dana", password="123")["ok"])
check("register ok", c.ask(action="register", username="dana", password="secret123")["ok"])
check("duplicate username rejected", not c.ask(action="register", username="dana", password="secret123")["ok"])
check("password is not stored in clear", "secret123" not in json.dumps(db.tables["clients"], default=str))
check("username is not stored in clear",
      "dana" not in json.dumps(db.tables["clients"], default=str) and len(db.tables["clients"][0]["username"]) == 64)
check("hash fits VARCHAR(64) and salt fits VARCHAR(32)",
      len(db.tables["clients"][0]["password_hash"]) == 64 and len(db.tables["clients"][0]["salt"]) == 32)
check("wrong password rejected", not c.ask(action="login", username="dana", password="nope123")["ok"])

r = c.ask(action="login", username="dana", password="secret123")
check("login ok, first time has no history", r["ok"] and r["last_session"] is None and r["pending_tasks"] == [])
check("ip/port saved on login", db.tables["clients"][0]["client_ip"] == "127.0.0.1")

r = c.ask(action="new_session", subject="מתמטיקה", duration=60)
check("new session has 3 tasks", r["ok"] and len(r["tasks"]) == 3)
tasks = r["tasks"]
check("complete task 1", c.ask(action="complete_task", task_id=tasks[0]["task_id"])["ok"])
check("complete task 2", c.ask(action="complete_task", task_id=tasks[1]["task_id"])["ok"])
c.ask(action="logout")

c2 = Client(port)
r = c2.ask(action="login", username="dana", password="secret123")
check("second login shows 2 of 3 done", r["last_session"]["completed"] == 2 and r["last_session"]["total"] == 3)
check("second login lists the 1 pending task", len(r["pending_tasks"]) == 1)

r = c2.ask(action="new_session", subject="מתמטיקה", duration=45)
descs = [t["description"] for t in r["tasks"]]
check("pending task carried into new session without duplicates",
      r["ok"] and len(r["tasks"]) == 4 and len(set(descs)) == 4)
check("carried task moved, not copied", len(db.tables["tasks"]) == 6)

c3 = Client(port)
c3.ask(action="register", username="avi", password="secret123")
c3.ask(action="login", username="avi", password="secret123")
check("cannot complete another client's task",
      not c3.ask(action="complete_task", task_id=tasks[2]["task_id"])["ok"])

check("bad duration rejected", not c2.ask(action="new_session", subject="x", duration="abc")["ok"])

guard = DdosGuard()
from constants import DDOS_BLOCK_AFTER

states = [guard.record("1.2.3.4") for _ in range(DDOS_BLOCK_AFTER + 5)]
check("ddos guard goes OK -> SUSPECTED -> BLOCKED",
      states[0] == "OK" and "SUSPECTED" in states and states[-1] == "BLOCKED" and guard.is_blocked("1.2.3.4"))
print("ALL OK")
