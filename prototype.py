"""
StudyFlow - אבטיפוס: בונה לתלמידה תוכנית למידה אישית בעזרת AI,
זוכר את ההתקדמות שלה בין כניסות, ואומר לה מה נשאר לה לעשות.
"""

import json
import os
import sys
import urllib.request
from datetime import datetime

DATA_FILE = "studyflow_data.json"
API_KEY = os.environ.get("GEMINI_API_KEY")  # אם אין מפתח - עובדים במצב הדגמה (mock)


# ---------- שמירה וטעינה (זיכרון בין כניסות) ----------

def load_data():
    if not os.path.exists(DATA_FILE):
        return {}
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ---------- ה-AI: יצירת תוכנית למידה ----------

def mock_ai(subject, minutes, pending):
    part = minutes // 3
    tasks = list(pending)
    tasks.append(f"חזרה על יסודות {subject} ({part} דק')")
    tasks.append(f"תרגול שאלות ב{subject} ({part} דק')")
    tasks.append(f"סיכום וחידוד נקודות קשות ({minutes - 2 * part} דק')")
    return tasks


def real_ai(subject, minutes, pending):
    prompt = (
        f'בנה תוכנית למידה לנושא "{subject}" לסשן של {minutes} דקות. '
        f"משימות שלא הושלמו בעבר: {pending or 'אין'}. "
        'החזר JSON בלבד: {"tasks": ["משימה 1", "משימה 2"]}'
    )
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={API_KEY}"
    )
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        text = json.loads(resp.read())["candidates"][0]["content"]["parts"][0]["text"]
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    return json.loads(text)["tasks"]


def generate_plan(subject, minutes, pending):
    if API_KEY:
        try:
            return real_ai(subject, minutes, pending)
        except Exception:
            pass
    return mock_ai(subject, minutes, pending)


# ---------- הלוגיקה המרכזית ----------

def get_pending(user):
    return [
        t["text"]
        for s in user["sessions"]
        for t in s["tasks"]
        if not t["done"] and not t.get("carried")
    ]


def create_session(data, username, subject, minutes):
    user = data.setdefault(username, {"sessions": []})
    pending = get_pending(user)
    plan = generate_plan(subject, minutes, pending)

    for s in user["sessions"]:
        for t in s["tasks"]:
            if not t["done"]:
                t["carried"] = True  # עברה לסשן החדש

    user["sessions"].append({
        "subject": subject,
        "minutes": minutes,
        "created": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "tasks": [{"text": text, "done": False} for text in plan],
    })
    save_data(data)
    return user["sessions"][-1]


def complete_task(data, username, task_index):
    data[username]["sessions"][-1]["tasks"][task_index]["done"] = True
    save_data(data)


def show_status(data, username):
    user = data.get(username)
    if not user or not user["sessions"]:
        print(f"שלום {username}! זו הכניסה הראשונה שלך - בואי נבנה את הסשן הראשון.")
        return
    last = user["sessions"][-1]
    done = sum(t["done"] for t in last["tasks"])
    print(f"ברוכה השבה {username}!")
    print(f"בפעם הקודמת ({last['created']}) למדת {last['subject']}: "
          f"הושלמו {done} מתוך {len(last['tasks'])} משימות.")
    remaining = [t["text"] for t in last["tasks"] if not t["done"]]
    if remaining:
        print("מה נשאר לך לעשות:")
        for text in remaining:
            print(f"  - {text}")


def print_plan(session):
    print(f"תוכנית למידה: {session['subject']}, {session['minutes']} דקות")
    for i, t in enumerate(session["tasks"], 1):
        mark = "x" if t["done"] else " "
        print(f"  {i}. [{mark}] {t['text']}")


# ---------- הדגמה: שתי כניסות רצופות של אותה תלמידה ----------

def demo():
    if os.path.exists(DATA_FILE):
        os.remove(DATA_FILE)
    username = "דנה"
    mode = "AI אמיתי (Gemini)" if API_KEY else "מצב הדגמה (AI מדומה)"
    print(f"=== StudyFlow prototype | {mode} ===\n")

    print("--- כניסה ראשונה ---")
    data = load_data()
    show_status(data, username)
    print('\nדנה מבקשת: "תבנה לי סשן של שעה במתמטיקה"')
    session = create_session(data, username, "מתמטיקה", 60)
    print_plan(session)
    complete_task(data, username, 0)
    complete_task(data, username, 1)
    print("\nדנה סימנה 2 משימות כהושלמו וסגרה את התוכנה.\n")

    print("--- כניסה שנייה (התוכנה נפתחה מחדש, הנתונים נטענים מהקובץ) ---")
    data = load_data()
    show_status(data, username)
    print('\nדנה מבקשת: "סשן של 45 דקות במתמטיקה"')
    session = create_session(data, username, "מתמטיקה", 45)
    print_plan(session)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    demo()
