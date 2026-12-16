"""
לקוח טקסטואלי (CLI) לשרת מעקב הלמידה.
"""

import socket
import getpass

from protocol import send_message, receive_message

HOST = "127.0.0.1"
PORT = 5050


def request(sock, buffer, action: str, **kwargs) -> dict:
    send_message(sock, {"action": action, **kwargs})
    return receive_message(sock, buffer)


def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((HOST, PORT))
    buffer = bytearray()
    print("התחברת לשרת מעקב הלמידה.")

    choice = input("יש לך כבר חשבון? (כ/ל): ").strip()
    username = input("שם משתמש: ").strip()
    password = getpass.getpass("סיסמה: ")

    if choice == "ל":
        resp = request(sock, buffer, "register", username=username, password=password)
        if not resp["ok"]:
            print("שגיאה:", resp["error"])
            return
        print("נרשמת בהצלחה! מתחברת...")

    resp = request(sock, buffer, "login", username=username, password=password)
    if not resp["ok"]:
        print("שגיאה:", resp["error"])
        return

    client_id = resp["client_id"]

    if resp["last_session"]:
        s = resp["last_session"]
        print(f"\nברוך/ה שובך! בפעם הקודמת למדת {s['subject']} ({s['completed']}/{s['total']} משימות הושלמו)")
    else:
        print("\nברוך/ה הבא/ה! זה הסשן הראשון שלך.")

    if resp["pending_tasks"]:
        print("משימות פתוחות מהפעם הקודמת:")
        for t in resp["pending_tasks"]:
            print(f"  - [{t['id']}] {t['description']}")

    print("\nבואו ניצור סשן למידה חדש.")
    subject = input("באיזה נושא תרצה/י ללמוד? ").strip()
    duration = int(input("כמה דקות יש לך? ").strip())

    resp = request(sock, buffer, "new_session", client_id=client_id, subject=subject, duration_minutes=duration)
    if not resp["ok"]:
        print("שגיאה:", resp["error"])
        return

    print(f"\nתוכנית הלמידה שלך ({subject}, {duration} דקות):")
    for i, task in enumerate(resp["tasks"], start=1):
        print(f"  {i}. {task}")

    sock.close()


if __name__ == "__main__":
    main()
