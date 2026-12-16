"""
שרת מעקב למידה - מקבל חיבורי לקוחות, מנהל אימות, DB, ופנייה ל-AI
ליצירת תוכניות למידה מותאמות אישית.
"""

import socket
import subprocess
import sys
import threading
from pathlib import Path

import database
from ai_service import generate_study_plan
from protocol import send_message, receive_message

HOST = "0.0.0.0"
PORT = 5050


def launch_gui_client():
    """פותח את חלון הלקוח הגרפי אוטומטית כתהליך נפרד, ברגע שהשרת מוכן לקבל חיבורים."""
    gui_path = Path(__file__).parent / "client_gui.py"
    subprocess.Popen([sys.executable, str(gui_path)])


def handle_register(msg: dict) -> dict:
    username = msg["username"]
    password = msg["password"]
    try:
        client_id = database.create_client(username, password)
    except Exception:
        return {"ok": False, "error": "שם המשתמש כבר תפוס"}
    return {"ok": True, "client_id": client_id}


def handle_login(msg: dict) -> dict:
    client_id = database.authenticate_client(msg["username"], msg["password"])
    if client_id is None:
        return {"ok": False, "error": "שם משתמש או סיסמה שגויים"}

    last_session, last_tasks = database.get_last_session(client_id)
    pending = database.get_pending_tasks(client_id)

    summary = None
    if last_session is not None:
        summary = {
            "subject": last_session["subject"],
            "created_at": last_session["created_at"],
            "completed": sum(1 for t in last_tasks if t["is_completed"]),
            "total": len(last_tasks),
        }

    return {
        "ok": True,
        "client_id": client_id,
        "last_session": summary,
        "pending_tasks": [{"id": t["id"], "description": t["description"]} for t in pending],
    }


def handle_new_session(msg: dict) -> dict:
    client_id = msg["client_id"]
    subject = msg["subject"]
    duration_minutes = msg["duration_minutes"]

    pending = database.get_pending_tasks(client_id)
    pending_descriptions = [t["description"] for t in pending]

    plan = generate_study_plan(subject, duration_minutes, pending_descriptions)
    task_list = plan.get("tasks", [])

    session_id = database.create_session(client_id, subject, duration_minutes)
    database.add_tasks(session_id, task_list)

    return {"ok": True, "session_id": session_id, "tasks": task_list}


def handle_complete_task(msg: dict) -> dict:
    database.complete_task(msg["task_id"])
    return {"ok": True}


HANDLERS = {
    "register": handle_register,
    "login": handle_login,
    "new_session": handle_new_session,
    "complete_task": handle_complete_task,
}


def handle_client(conn: socket.socket, addr):
    print(f"[+] חיבור חדש מ-{addr}")
    buffer = bytearray()
    try:
        with conn:
            while True:
                msg = receive_message(conn, buffer)
                if msg is None:
                    break
                action = msg.get("action")
                handler = HANDLERS.get(action)
                if handler is None:
                    send_message(conn, {"ok": False, "error": f"פעולה לא מוכרת: {action}"})
                    continue
                try:
                    response = handler(msg)
                except Exception as e:
                    response = {"ok": False, "error": str(e)}
                send_message(conn, response)
    finally:
        print(f"[-] חיבור נסגר עם {addr}")


def main():
    database.init_db()
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((HOST, PORT))
    server_socket.listen()
    print(f"[*] השרת מאזין על {HOST}:{PORT}")

    launch_gui_client()

    try:
        while True:
            conn, addr = server_socket.accept()
            thread = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            thread.start()
    except KeyboardInterrupt:
        print("\n[*] השרת נסגר")
    finally:
        server_socket.close()


if __name__ == "__main__":
    main()
