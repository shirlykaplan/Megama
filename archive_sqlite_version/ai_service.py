"""
שכבת חיבור ל-AI (Gemini API) ליצירת תוכניות למידה.
אם אין מפתח API מוגדר (GEMINI_API_KEY), נעשה שימוש בתשובת mock
כדי שאפשר יהיה לפתח ולהריץ את הפרויקט גם בלי מפתח.
"""

import os
import json

API_KEY = os.environ.get("GEMINI_API_KEY")


def _build_prompt(subject: str, duration_minutes: int, pending_tasks: list[str]) -> str:
    pending_text = (
        "המשימות הבאות עדיין לא הושלמו מסשן קודם: " + ", ".join(pending_tasks)
        if pending_tasks
        else "אין משימות פתוחות מסשנים קודמים."
    )
    return f"""
את/ה עוזר/ת למידה. בנה/י תוכנית למידה (playlist) לנושא "{subject}"
לסשן של {duration_minutes} דקות.
{pending_text}

החזר/י תשובה בפורמט JSON בלבד, במבנה הבא:
{{"tasks": ["משימה 1", "משימה 2", "..."]}}
"""


def _mock_response(subject: str, duration_minutes: int, pending_tasks: list[str]) -> dict:
    tasks = list(pending_tasks)
    tasks.append(f"חזרה על יסודות {subject} ({duration_minutes // 3} דקות)")
    tasks.append(f"תרגול שאלות ב{subject} ({duration_minutes // 3} דקות)")
    tasks.append(f"סיכום וחידוד נקודות קשות ({duration_minutes - 2 * (duration_minutes // 3)} דקות)")
    return {"tasks": tasks}


def generate_study_plan(subject: str, duration_minutes: int, pending_tasks: list[str]) -> dict:
    if not API_KEY:
        return _mock_response(subject, duration_minutes, pending_tasks)

    import urllib.request

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={API_KEY}"
    )
    prompt = _build_prompt(subject, duration_minutes, pending_tasks)
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
        text = result["candidates"][0]["content"]["parts"][0]["text"]
        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return json.loads(text)
    except Exception:
        return _mock_response(subject, duration_minutes, pending_tasks)
