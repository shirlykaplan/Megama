"""
לקוח גרפי (GUI) ל-StudyFlow - כל האינטראקציה מתבצעת בחלון, בלי טרמינל.
"""

import socket
import tkinter as tk
from tkinter import messagebox, ttk

from protocol import send_message, receive_message
import theme

HOST = "127.0.0.1"
PORT = 5050

WINDOW_W, WINDOW_H = 480, 700
CARD_W, CARD_H = 380, 540


class LearningClient:
    def __init__(self):
        self.sock = None
        self.buffer = bytearray()
        self.client_id = None

        self.root = tk.Tk()
        self.root.title("StudyFlow - מעקב למידה חכם")
        self.root.geometry(f"{WINDOW_W}x{WINDOW_H}")
        self.root.resizable(False, False)
        self.root.configure(bg=theme.BG_BOTTOM)

        self.login_canvas = None
        self.main_frame = None

        self._connect()
        self._build_login_screen()
        self.root.mainloop()

    def _connect(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((HOST, PORT))
        except ConnectionRefusedError:
            messagebox.showerror("שגיאה", "לא ניתן להתחבר לשרת.\nוודאי שהרצת קודם את server.py")
            self.root = None
            raise SystemExit

    def request(self, action: str, **kwargs) -> dict:
        send_message(self.sock, {"action": action, **kwargs})
        return receive_message(self.sock, self.buffer)

    # ---------- מסך התחברות / הרשמה ----------

    def _build_login_screen(self):
        canvas = tk.Canvas(self.root, width=WINDOW_W, height=WINDOW_H, highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)
        self.login_canvas = canvas

        theme.draw_vertical_gradient(canvas, WINDOW_W, WINDOW_H, theme.BG_TOP, theme.BG_BOTTOM)

        card_x1 = (WINDOW_W - CARD_W) / 2
        card_y1 = (WINDOW_H - CARD_H) / 2 - 10
        card_x2 = card_x1 + CARD_W
        card_y2 = card_y1 + CARD_H
        theme.draw_card_with_shadow(canvas, card_x1, card_y1, card_x2, card_y2)

        content = tk.Frame(canvas, bg=theme.CARD_BG)
        canvas.create_window(
            (card_x1 + card_x2) / 2, (card_y1 + card_y2) / 2,
            window=content, width=CARD_W - 60, height=CARD_H - 50,
        )

        tk.Label(
            content, text="StudyFlow", font=theme.FONT_TITLE,
            bg=theme.CARD_BG, fg=theme.ACCENT_HOVER,
        ).pack(pady=(10, 0))

        tk.Label(
            content, text="המסלול האישי שלך ללמידה חכמה",
            font=theme.FONT_SUBTITLE, bg=theme.CARD_BG, fg=theme.TEXT_MUTED,
        ).pack(pady=(0, 25))

        tk.Label(content, text="שם משתמש", font=theme.FONT_LABEL, bg=theme.CARD_BG, fg=theme.TEXT_MUTED, anchor="e").pack(fill="x")
        self.username_entry = tk.Entry(content, justify="right")
        theme.style_entry(self.username_entry)
        self.username_entry.pack(fill="x", ipady=8, pady=(4, 16))

        tk.Label(content, text="סיסמה", font=theme.FONT_LABEL, bg=theme.CARD_BG, fg=theme.TEXT_MUTED, anchor="e").pack(fill="x")
        self.password_entry = tk.Entry(content, show="•", justify="right")
        theme.style_entry(self.password_entry)
        self.password_entry.pack(fill="x", ipady=8, pady=(4, 20))

        theme.make_hover_button(content, "התחברות", self._on_login).pack(fill="x", pady=(0, 10))
        theme.make_hover_button(
            content, "הרשמה", self._on_register,
            bg=theme.INPUT_BG, hover=theme.ACCENT_DARK,
        ).pack(fill="x")

        self.login_status = tk.Label(content, text="", font=theme.FONT_LABEL, bg=theme.CARD_BG, fg=theme.ERROR, wraplength=CARD_W - 60)
        self.login_status.pack(pady=(14, 0))

        self.root.bind("<Return>", lambda e: self._on_login())

    def _on_register(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()
        if not username or not password:
            self.login_status.config(fg=theme.ERROR, text="נא למלא שם משתמש וסיסמה")
            return
        resp = self.request("register", username=username, password=password)
        if not resp["ok"]:
            self.login_status.config(fg=theme.ERROR, text=resp["error"])
            return
        self.login_status.config(fg=theme.SUCCESS, text="נרשמת בהצלחה! אפשר להתחבר עכשיו")

    def _on_login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()
        resp = self.request("login", username=username, password=password)
        if not resp["ok"]:
            self.login_status.config(fg=theme.ERROR, text=resp["error"])
            return

        self.client_id = resp["client_id"]
        self.root.unbind("<Return>")
        self.login_canvas.destroy()
        self._build_main_screen(resp)

    # ---------- מסך ראשי ----------

    def _build_main_screen(self, login_resp: dict):
        self.root.configure(bg=theme.BG_BOTTOM)
        self.main_frame = tk.Frame(self.root, bg=theme.BG_BOTTOM, padx=24, pady=20)
        self.main_frame.pack(fill="both", expand=True)

        tk.Label(
            self.main_frame, text="StudyFlow", font=("Segoe UI", 20, "bold"),
            bg=theme.BG_BOTTOM, fg=theme.ACCENT_HOVER,
        ).pack(anchor="center", pady=(0, 15))

        if login_resp["last_session"]:
            s = login_resp["last_session"]
            history_text = (
                f"בפעם הקודמת למדת {s['subject']}\n"
                f"הושלמו {s['completed']} מתוך {s['total']} משימות"
            )
        else:
            history_text = "זהו הסשן הראשון שלך - בהצלחה!"

        tk.Label(
            self.main_frame, text=history_text, font=theme.FONT_SUBTITLE,
            bg=theme.BG_BOTTOM, fg=theme.TEXT_LIGHT, justify="right",
        ).pack(pady=5, fill="x")

        tk.Label(
            self.main_frame, text="משימות פתוחות", font=theme.FONT_SECTION,
            bg=theme.BG_BOTTOM, fg=theme.TEXT_LIGHT, anchor="e",
        ).pack(fill="x", pady=(16, 4))

        self.pending_list = tk.Listbox(
            self.main_frame, height=5, justify="right", bg=theme.INPUT_BG, fg=theme.TEXT_LIGHT,
            relief="flat", highlightthickness=0, selectbackground=theme.ACCENT, font=theme.FONT_LABEL,
        )
        self.pending_list.pack(fill="x")
        for t in login_resp["pending_tasks"]:
            self.pending_list.insert(tk.END, t["description"])

        ttk.Separator(self.main_frame).pack(fill="x", pady=18)

        tk.Label(
            self.main_frame, text="יצירת סשן למידה חדש", font=theme.FONT_SECTION,
            bg=theme.BG_BOTTOM, fg=theme.TEXT_LIGHT,
        ).pack(pady=5)

        tk.Label(self.main_frame, text="נושא", font=theme.FONT_LABEL, bg=theme.BG_BOTTOM, fg=theme.TEXT_MUTED, anchor="e").pack(fill="x")
        self.subject_entry = tk.Entry(self.main_frame, justify="right")
        theme.style_entry(self.subject_entry)
        self.subject_entry.pack(fill="x", ipady=6, pady=(4, 12))

        tk.Label(self.main_frame, text="משך (בדקות)", font=theme.FONT_LABEL, bg=theme.BG_BOTTOM, fg=theme.TEXT_MUTED, anchor="e").pack(fill="x")
        self.duration_entry = tk.Entry(self.main_frame, justify="right")
        theme.style_entry(self.duration_entry)
        self.duration_entry.insert(0, "60")
        self.duration_entry.pack(fill="x", ipady=6, pady=(4, 14))

        theme.make_hover_button(self.main_frame, "צור תוכנית למידה", self._on_new_session).pack(fill="x", pady=(0, 14))

        self.plan_list = tk.Listbox(
            self.main_frame, height=6, justify="right", bg=theme.INPUT_BG, fg=theme.TEXT_LIGHT,
            relief="flat", highlightthickness=0, selectbackground=theme.ACCENT, font=theme.FONT_LABEL,
        )
        self.plan_list.pack(fill="both", expand=True)

    def _on_new_session(self):
        subject = self.subject_entry.get().strip()
        duration_text = self.duration_entry.get().strip()
        if not subject or not duration_text.isdigit():
            messagebox.showwarning("שגיאה", "נא למלא נושא ומספר דקות תקין")
            return

        resp = self.request(
            "new_session",
            client_id=self.client_id,
            subject=subject,
            duration_minutes=int(duration_text),
        )
        if not resp["ok"]:
            messagebox.showerror("שגיאה", resp["error"])
            return

        self.plan_list.delete(0, tk.END)
        for task in resp["tasks"]:
            self.plan_list.insert(tk.END, task)


if __name__ == "__main__":
    LearningClient()
