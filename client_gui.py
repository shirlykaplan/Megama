"""StudyFlow client: everything the student does happens in this window."""

import json
import logging
import os
import random
import socket
import time
import tkinter as tk
from tkinter import messagebox, ttk

import theme
from constants import ASSETS_DIR, BASE_DIR, IP, PORT
from encrypt import Encryption

WINDOW_W, WINDOW_H = 480, 700
CARD_W, CARD_H = 380, 540

SUBJECTS = ["מתמטיקה", "אנגלית", "פיזיקה", "היסטוריה", "ספרות", "מחשבים"]
DURATIONS = [15, 30, 45, 60]
THINK_TIME_SECONDS = (0.2, 0.8)
TASK_COMPLETION_CHANCE = 0.6


class ServerConnection:
    """Encrypted request/response connection to the server. Used by both the window and the scripted client."""

    def __init__(self):
        self.encryptor = Encryption()
        self.sock = socket.create_connection((IP, PORT), timeout=10)
        self.sock.settimeout(None)

    def request(self, action, **kwargs):
        message = json.dumps({"action": action, **kwargs}, ensure_ascii=False)
        try:
            self.encryptor.send_encrypted_message(self.sock, message)
            raw = self.encryptor.receive_encrypted_message(self.sock)
        except (OSError, ValueError) as exc:
            raise ConnectionError(str(exc))
        if not raw:
            raise ConnectionError("the server closed the connection")
        return json.loads(raw)

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


class LearningClient:
    def __init__(self):
        self.connection = None
        self.tasks = []

        self.root = tk.Tk()
        self.root.title("StudyFlow - מעקב למידה חכם")
        height = min(WINDOW_H, self.root.winfo_screenheight() - 80)
        self.root.geometry(f"{WINDOW_W}x{height}")
        self.root.minsize(WINDOW_W, 500)
        self.root.bind("<F11>", lambda e: self.root.attributes("-fullscreen", not self.root.attributes("-fullscreen")))
        self.root.bind("<Escape>", lambda e: self.root.attributes("-fullscreen", False))
        self.root.configure(bg=theme.BG_BOTTOM)
        try:
            self.root._icon = tk.PhotoImage(file=str(ASSETS_DIR / "icon.png"))
            self.root.iconphoto(True, self.root._icon)
        except tk.TclError:
            pass

        self._connect()
        self._build_login_screen()
        self.root.mainloop()

    def _connect(self):
        try:
            self.connection = ServerConnection()
        except OSError:
            messagebox.showerror("StudyFlow", "לא ניתן להתחבר לשרת.\nוודאי שהרצת את server.py")
            raise SystemExit(1)

    def request(self, action, **kwargs):
        try:
            return self.connection.request(action, **kwargs)
        except ConnectionError:
            messagebox.showerror("StudyFlow", "החיבור לשרת נותק.")
            self.root.destroy()
            raise SystemExit(1)

    # ---------- login screen ----------

    def _build_login_screen(self):
        canvas = tk.Canvas(self.root, width=WINDOW_W, height=WINDOW_H, highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)
        self.login_canvas = canvas
        content = tk.Frame(canvas, bg=theme.CARD_BG)
        card_window = canvas.create_window(0, 0, window=content, width=CARD_W - 60, height=CARD_H - 50)

        def redraw(event):
            """Repaints the background and keeps the card in the middle whenever the window size changes."""
            for item in canvas.find_all():
                if item != card_window:
                    canvas.delete(item)
            theme.draw_vertical_gradient(canvas, event.width, event.height, theme.BG_TOP, theme.BG_BOTTOM)
            x1 = (event.width - CARD_W) / 2
            y1 = (event.height - CARD_H) / 2 - 10
            theme.draw_card_with_shadow(canvas, x1, y1, x1 + CARD_W, y1 + CARD_H)
            canvas.coords(card_window, x1 + CARD_W / 2, y1 + CARD_H / 2)

        canvas.bind("<Configure>", redraw)

        tk.Label(content, text="StudyFlow", font=theme.FONT_TITLE, bg=theme.CARD_BG, fg=theme.ACCENT_HOVER).pack(pady=(10, 0))
        tk.Label(content, text="המסלול האישי שלך ללמידה חכמה", font=theme.FONT_SUBTITLE,
                 bg=theme.CARD_BG, fg=theme.TEXT_MUTED).pack(pady=(0, 25))

        tk.Label(content, text="שם משתמש", font=theme.FONT_LABEL, bg=theme.CARD_BG, fg=theme.TEXT_MUTED, anchor="e").pack(fill="x")
        self.username_entry = tk.Entry(content, justify="right")
        theme.style_entry(self.username_entry)
        self.username_entry.pack(fill="x", ipady=8, pady=(4, 16))

        tk.Label(content, text="סיסמה", font=theme.FONT_LABEL, bg=theme.CARD_BG, fg=theme.TEXT_MUTED, anchor="e").pack(fill="x")
        self.password_entry = tk.Entry(content, show="•", justify="right")
        theme.style_entry(self.password_entry)
        self.password_entry.pack(fill="x", ipady=8, pady=(4, 20))

        theme.make_hover_button(content, "התחברות", self._on_login).pack(fill="x", pady=(0, 10))
        theme.make_hover_button(content, "הרשמה", self._on_register, bg=theme.INPUT_BG, hover=theme.ACCENT_DARK).pack(fill="x")

        self.login_status = tk.Label(content, text="", font=theme.FONT_LABEL, bg=theme.CARD_BG,
                                     fg=theme.ERROR, wraplength=CARD_W - 60)
        self.login_status.pack(pady=(14, 0))
        self.root.bind("<Return>", lambda e: self._on_login())

    def _on_register(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()
        if not username or not password:
            self.login_status.config(fg=theme.ERROR, text="נא למלא שם משתמש וסיסמה")
            return
        resp = self.request("register", username=username, password=password)
        if resp["ok"]:
            self.login_status.config(fg=theme.SUCCESS, text="נרשמת בהצלחה! אפשר להתחבר עכשיו")
        else:
            self.login_status.config(fg=theme.ERROR, text=resp["error"])

    def _on_login(self):
        resp = self.request("login", username=self.username_entry.get().strip(), password=self.password_entry.get())
        if not resp["ok"]:
            self.login_status.config(fg=theme.ERROR, text=resp["error"])
            return
        self.root.unbind("<Return>")
        self.login_canvas.destroy()
        self._build_main_screen(resp)

    # ---------- main screen ----------

    def _listbox(self, parent, height):
        return tk.Listbox(
            parent, height=height, justify="right", bg=theme.INPUT_BG, fg=theme.TEXT_LIGHT, relief="flat",
            highlightthickness=0, selectbackground=theme.ACCENT, font=theme.FONT_LABEL, activestyle="none",
        )

    def _build_main_screen(self, login_resp):
        self.root.minsize(860, 560)
        self.root.state("zoomed")  # open the main screen maximized
        frame = tk.Frame(self.root, bg=theme.BG_BOTTOM, padx=24, pady=12)
        frame.pack(fill="both", expand=True)
        self.main_frame = frame

        tk.Label(frame, text="StudyFlow", font=("Segoe UI", 20, "bold"), bg=theme.BG_BOTTOM, fg=theme.ACCENT_HOVER).pack(pady=(0, 6))
        tk.Label(frame, text=f"שלום, {login_resp['username']}", font=theme.FONT_SECTION, bg=theme.BG_BOTTOM, fg=theme.TEXT_LIGHT).pack()

        last = login_resp["last_session"]
        history = (f"בפעם הקודמת ({last['created_at']}) למדת {last['subject']}\n"
                   f"הושלמו {last['completed']} מתוך {last['total']} משימות") if last else "זהו הסשן הראשון שלך - בהצלחה!"
        tk.Label(frame, text=history, font=theme.FONT_SUBTITLE, bg=theme.BG_BOTTOM, fg=theme.TEXT_MUTED, justify="center").pack(pady=(6, 10))

        # two columns: the form on the right, the plan on the left with the full height of the window
        body = tk.Frame(frame, bg=theme.BG_BOTTOM)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=3, uniform="col")
        body.columnconfigure(1, weight=2, uniform="col")
        body.rowconfigure(0, weight=1)
        plan_column = tk.Frame(body, bg=theme.BG_BOTTOM)
        plan_column.grid(row=0, column=0, sticky="nsew", padx=(0, 20))
        form = tk.Frame(body, bg=theme.BG_BOTTOM)
        form.grid(row=0, column=1, sticky="nsew")

        tk.Label(form, text="משימות פתוחות מהפעם הקודמת", font=theme.FONT_LABEL, bg=theme.BG_BOTTOM, fg=theme.TEXT_MUTED, anchor="e").pack(fill="x")
        self.pending_list = self._listbox(form, 4)
        self.pending_list.pack(fill="x", pady=(4, 12))
        for task in login_resp["pending_tasks"]:
            self.pending_list.insert(tk.END, task["description"])

        tk.Label(form, text="נושא", font=theme.FONT_LABEL, bg=theme.BG_BOTTOM, fg=theme.TEXT_MUTED, anchor="e").pack(fill="x")
        self.subject_entry = tk.Entry(form, justify="right")
        theme.style_entry(self.subject_entry)
        self.subject_entry.pack(fill="x", ipady=6, pady=(4, 10))

        tk.Label(form, text="משך (בדקות)", font=theme.FONT_LABEL, bg=theme.BG_BOTTOM, fg=theme.TEXT_MUTED, anchor="e").pack(fill="x")
        self.duration_entry = tk.Entry(form, justify="right")
        theme.style_entry(self.duration_entry)
        self.duration_entry.insert(0, "60")
        self.duration_entry.pack(fill="x", ipady=6, pady=(4, 12))

        theme.make_hover_button(form, "צור תוכנית למידה", self._on_new_session).pack(fill="x", pady=(0, 12))

        tk.Label(plan_column, text="התוכנית שלך (לחיצה כפולה = הושלמה)", font=theme.FONT_LABEL,
                 bg=theme.BG_BOTTOM, fg=theme.TEXT_MUTED, anchor="e").pack(fill="x")
        box = tk.Frame(plan_column, bg=theme.BG_BOTTOM)
        box.pack(fill="both", expand=True, pady=(4, 0))
        scrollbar = tk.Scrollbar(box, orient="vertical")
        scrollbar.pack(side="left", fill="y")
        self.plan_list = self._listbox(box, 6)
        self.plan_list.pack(side="right", fill="both", expand=True)
        self.plan_list.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.plan_list.yview)
        self.plan_list.bind("<Double-Button-1>", self._on_task_double_click)

    def _render_plan(self):
        top = self.plan_list.yview()[0]
        self.plan_list.delete(0, tk.END)
        for task in self.tasks:
            mark = "x" if task["is_completed"] else " "
            self.plan_list.insert(tk.END, f"[{mark}] {task['description']}")
        self.plan_list.yview_moveto(top)

    def _on_new_session(self):
        subject = self.subject_entry.get().strip()
        duration = self.duration_entry.get().strip()
        if not subject or not duration.isdigit():
            messagebox.showwarning("StudyFlow", "נא למלא נושא ומספר דקות תקין")
            return
        resp = self.request("new_session", subject=subject, duration=int(duration))
        if not resp["ok"]:
            messagebox.showerror("StudyFlow", resp["error"])
            return
        self.tasks = resp["tasks"]
        self.pending_list.delete(0, tk.END)
        self._render_plan()

    def _on_task_double_click(self, _event):
        selection = self.plan_list.curselection()
        if not selection:
            return
        task = self.tasks[selection[0]]
        if task["is_completed"]:
            return
        resp = self.request("complete_task", task_id=task["task_id"])
        if resp["ok"]:
            task["is_completed"] = True
            self._render_plan()
        else:
            messagebox.showerror("StudyFlow", resp["error"])


# ---------- scripted client: replaces the window and makes the user's decisions by itself ----------

def read_credentials(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return lines[0].strip(), lines[1]


def _pause():
    time.sleep(random.uniform(*THINK_TIME_SECONDS))


def run_scripted_client(path):
    """Plays a whole user visit from a credentials file. Returns the outcome:
    LOGIN_OK (existing client), NEW_CLIENT (registered, then logged in), LOGIN_FAILED or ERROR."""
    name = path.stem
    log = lambda text: logging.info("[%s] %s", name, text)
    connection = None
    try:
        username, password = read_credentials(path)
        connection = ServerConnection()
        outcome = "LOGIN_OK"

        resp = connection.request("login", username=username, password=password)
        if not resp["ok"]:
            log(f"login of '{username}' failed ({resp['error']}), trying to register")
            _pause()
            registered = connection.request("register", username=username, password=password)
            log("registered as a new client" if registered["ok"] else f"register failed ({registered['error']})")
            _pause()
            resp = connection.request("login", username=username, password=password)
            outcome = "NEW_CLIENT" if registered["ok"] else "LOGIN_OK"
        if not resp["ok"]:
            log(f"giving up: {resp['error']}")
            return "LOGIN_FAILED"

        last = resp["last_session"]
        if last:
            log(f"welcome back, last time: {last['subject']} ({last['completed']}/{last['total']} done), "
                f"{len(resp['pending_tasks'])} pending tasks")
        else:
            log("first visit, no history yet")

        _pause()
        subject, duration = random.choice(SUBJECTS), random.choice(DURATIONS)
        session = connection.request("new_session", subject=subject, duration=duration)
        if not session["ok"]:
            log(f"new session failed: {session['error']}")
            return "ERROR"
        log(f"new session: {subject}, {duration} min, {len(session['tasks'])} tasks")

        done = 0
        for task in session["tasks"]:
            if random.random() < TASK_COMPLETION_CHANCE:
                _pause()
                if connection.request("complete_task", task_id=task["task_id"])["ok"]:
                    done += 1
        log(f"completed {done} of {len(session['tasks'])} tasks")

        connection.request("logout")
        return outcome
    except Exception as exc:
        logging.exception("[%s] error: %s", name, exc)
        return f"ERROR: {exc}"
    finally:
        if connection:
            connection.close()


def run_client():
    """Entry point of the client. In automation mode (set by run_multiple_clients.py) a random
    credentials_x.txt file, if it exists, is used instead of the window."""
    x = random.randint(0, 9)
    credentials_path = BASE_DIR / f"credentials_{x}.txt"
    if os.environ.get("STUDYFLOW_AUTOMATION") == "1" and credentials_path.exists():
        return run_scripted_client(credentials_path)
    LearningClient()


if __name__ == "__main__":
    run_client()
