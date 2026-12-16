"""StudyFlow server: socket server + management window. Run this file; the client window opens automatically."""

import queue
import socket
import subprocess
import sys
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, scrolledtext

from PIL import Image, ImageTk

import theme
from connection import DdosGuard, handle_connection
from constants import ASSETS_DIR, BASE_DIR, DB_CONFIG, PORT
from db_manager import DatabaseManager
from service import StudyService

BIND_HOST = "0.0.0.0"


def fail(message):
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("StudyFlow", message)
    root.destroy()
    raise SystemExit(1)


def connect_database():
    if not DB_CONFIG["password"]:
        fail("לא הוגדרה סיסמת MySQL.\nהעתיקי את .env.example לקובץ .env ומלאי את STUDYFLOW_DB_PASSWORD.")
    db = DatabaseManager(DB_CONFIG["host"], DB_CONFIG["user"], DB_CONFIG["password"], DB_CONFIG["database"])
    try:
        tables = db.show_tables()
    except Exception as exc:
        fail(f"לא ניתן להתחבר למסד הנתונים:\n{exc}\n\nבדקי את פרטי ההתחברות ב-.env והריצי פעם אחת את setup_db.py")
    if "clients" not in tables:
        fail("הטבלאות עדיין לא נוצרו. הריצי פעם אחת את setup_db.py")
    return db


class ServerApp:
    def __init__(self):
        self.service = StudyService(connect_database())
        self.guard = DdosGuard()
        self.ui_events = queue.Queue()
        self.client_ids = []
        self.server_socket = self._open_socket()

        self.root = tk.Tk()
        self.root.title("StudyFlow - שרת")
        self.root.geometry("560x680")
        self.root.configure(bg=theme.BG_BOTTOM)
        self.root.withdraw()
        self._set_icon(self.root)
        self._show_splash()

    def _open_socket(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((BIND_HOST, PORT))
        except OSError:
            fail(f"הפורט {PORT} תפוס. כנראה שרת StudyFlow אחר כבר רץ.")
        sock.listen()
        return sock

    @staticmethod
    def _set_icon(window):
        try:
            window._icon = tk.PhotoImage(file=str(ASSETS_DIR / "icon.png"))
            window.iconphoto(True, window._icon)
        except tk.TclError:
            pass

    def _show_splash(self):
        splash = tk.Toplevel(self.root)
        splash.overrideredirect(True)
        image = Image.open(ASSETS_DIR / "splash.png")
        splash._photo = ImageTk.PhotoImage(image)
        x = (splash.winfo_screenwidth() - image.width) // 2
        y = (splash.winfo_screenheight() - image.height) // 2
        splash.geometry(f"{image.width}x{image.height}+{x}+{y}")
        tk.Label(splash, image=splash._photo, bd=0).pack()
        self._play_music()
        self.root.after(2200, lambda: (splash.destroy(), self._build_window()))

    def _play_music(self):
        try:
            import pygame
            pygame.mixer.init()
            pygame.mixer.music.load(str(ASSETS_DIR / "ambient.wav"))
            pygame.mixer.music.set_volume(0.3)
            pygame.mixer.music.play(-1)
        except Exception:
            pass

    # ---------- main window ----------

    def _build_window(self):
        root = self.root
        root.deiconify()

        tk.Label(root, text="StudyFlow", font=("Segoe UI", 26, "bold"), bg=theme.BG_BOTTOM,
                 fg=theme.ACCENT_HOVER).pack(pady=(16, 0))
        tk.Label(root, text="שרת מעקב למידה אישי", font=theme.FONT_SUBTITLE, bg=theme.BG_BOTTOM,
                 fg=theme.TEXT_MUTED).pack(pady=(0, 12))

        tk.Label(root, text="לקוחות רשומים (לחיצה כפולה לפרטים)", font=theme.FONT_LABEL, bg=theme.BG_BOTTOM,
                 fg=theme.TEXT_MUTED, anchor="e").pack(fill="x", padx=18)
        self.client_list = tk.Listbox(
            root, height=9, bg=theme.INPUT_BG, fg=theme.TEXT_LIGHT, relief="flat", highlightthickness=0,
            selectbackground=theme.ACCENT, font=theme.FONT_INPUT, justify="right",
        )
        self.client_list.pack(fill="x", padx=18, pady=(4, 12))
        self.client_list.bind("<Double-Button-1>", self._on_client_double_click)

        tk.Label(root, text="יומן פעילות", font=theme.FONT_LABEL, bg=theme.BG_BOTTOM,
                 fg=theme.TEXT_MUTED, anchor="e").pack(fill="x", padx=18)
        self.log_box = scrolledtext.ScrolledText(
            root, height=14, state=tk.DISABLED, wrap=tk.WORD, bg=theme.CARD_BG, fg=theme.TEXT_LIGHT,
            relief="flat", highlightthickness=0, font=("Consolas", 10),
        )
        self.log_box.pack(fill="both", expand=True, padx=18, pady=(4, 18))

        self.refresh_clients()
        self.log(f"השרת מאזין על פורט {PORT}")
        threading.Thread(target=self._accept_loop, daemon=True).start()
        self._poll_events()
        subprocess.Popen([sys.executable, str(BASE_DIR / "client_gui.py")])

    # ---------- thread-safe UI updates ----------

    def log(self, message):
        self.ui_events.put(("log", f"[{datetime.now():%H:%M:%S}] {message}"))

    def request_refresh(self):
        self.ui_events.put(("clients", None))

    def _poll_events(self):
        try:
            while True:
                kind, payload = self.ui_events.get_nowait()
                if kind == "log":
                    self.log_box.config(state=tk.NORMAL)
                    self.log_box.insert(tk.END, payload + "\n")
                    self.log_box.config(state=tk.DISABLED)
                    self.log_box.yview(tk.END)
                else:
                    self.refresh_clients()
        except queue.Empty:
            pass
        self.root.after(200, self._poll_events)

    def refresh_clients(self):
        try:
            clients = self.service.list_clients()
        except Exception as exc:
            self.log(f"שגיאה בקריאת הלקוחות: {exc}")
            return
        self.client_list.delete(0, tk.END)
        self.client_ids = []
        for c in clients:
            self.client_ids.append(c["client_id"])
            self.client_list.insert(tk.END, f"לקוח {c['client_id']}  ({c['username'][:12]}…)   [{c['client_ddos_status']}]")

    def _accept_loop(self):
        while True:
            try:
                sock, addr = self.server_socket.accept()
            except OSError:
                return
            threading.Thread(
                target=handle_connection,
                args=(sock, addr, self.service, self.guard, self.log, self.request_refresh),
                daemon=True,
            ).start()

    # ---------- client windows ----------

    def _themed_window(self, title, size):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry(size)
        win.configure(bg=theme.BG_BOTTOM)
        return win

    def _on_client_double_click(self, _event):
        selection = self.client_list.curselection()
        if not selection:
            return
        client_id = self.client_ids[selection[0]]
        details = self.service.client_details(client_id)
        if details is None:
            return
        win = self._themed_window(f"פרטי לקוח - {details['username']}", "380x330")
        rows = [
            ("מזהה", details["client_id"]), ("שם משתמש (hash)", details["username"][:16] + "…"),
            ("כתובת IP", details["ip"]), ("פורט", details["port"]),
            ("סטטוס עומס", details["ddos_status"]), ("נרשם/ה ב", details["created_at"]),
            ("מספר סשנים", details["sessions"]),
        ]
        for label, value in rows:
            tk.Label(win, text=f"{label}: {value}", font=theme.FONT_INPUT, bg=theme.BG_BOTTOM,
                     fg=theme.TEXT_LIGHT, anchor="e").pack(fill="x", padx=20, pady=3)
        theme.make_hover_button(win, "היסטוריית למידה", lambda: self._show_history(client_id, f"לקוח {client_id}")
                                ).pack(pady=16)

    def _show_history(self, client_id, username):
        win = self._themed_window(f"היסטוריה - {username}", "520x460")
        box = scrolledtext.ScrolledText(win, wrap=tk.WORD, bg=theme.CARD_BG, fg=theme.TEXT_LIGHT, relief="flat",
                                        highlightthickness=0, font=theme.FONT_INPUT)
        box.pack(fill="both", expand=True, padx=14, pady=14)
        history = self.service.client_history(client_id)
        if not history:
            box.insert(tk.END, "עדיין אין סשנים ללקוח זה.")
        for session in history:
            box.insert(tk.END, f"{session['created_at']}  |  {session['subject']}  ({session['duration']} דק')\n")
            for task in session["tasks"]:
                mark = "x" if task["is_completed"] else " "
                box.insert(tk.END, f"    [{mark}] {task['description']}\n")
            box.insert(tk.END, "\n")
        box.config(state=tk.DISABLED)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    ServerApp().run()
