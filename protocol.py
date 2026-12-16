"""
פרוטוקול תקשורת פשוט בין שרת ללקוח: הודעות JSON מופרדות ב-newline.
"""

import json
import socket

ENCODING = "utf-8"


def send_message(sock: socket.socket, message: dict):
    data = (json.dumps(message, ensure_ascii=False) + "\n").encode(ENCODING)
    sock.sendall(data)


def receive_message(sock: socket.socket, buffer: bytearray) -> dict | None:
    """
    קורא מה-socket עד שמוצא הודעה שלמה (עד \\n) בתוך ה-buffer הנתון.
    ה-buffer נשמר אצל הקורא כדי לתמוך בהודעות שמגיעות בחלקים.
    """
    while b"\n" not in buffer:
        chunk = sock.recv(4096)
        if not chunk:
            return None
        buffer.extend(chunk)

    line, _, rest = buffer.partition(b"\n")
    buffer.clear()
    buffer.extend(rest)    
    return json.loads(line.decode(ENCODING))
