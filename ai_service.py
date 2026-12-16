"""
יצירת תוכניות למידה בעזרת Gemini API.
אם אין מפתח (GEMINI_API_KEY) או שהקריאה נכשלת, נבנית תוכנית ברירת מחדל.
הפונקציה מחזירה רק משימות חדשות: המשימות הפתוחות מסשנים קודמים נשמרות על ידי השרת.
"""

import json
import os
import urllib.request

import constants  # noqa: F401  (loads .env)

API_KEY = os.environ.get("GEMINI_API_KEY")


def _build_prompt(subject: str, duration_minutes: int, pending_tasks: list[str]) -> str:
    pending_text = (
        "המשימות הבאות עדיין פתוחות והן כבר חלק מהסשן, אל תחזור עליהן: " + ", ".join(pending_tasks)
        if pending_tasks
        else "אין משימות פתוחות מסשנים קודמים."
    )
    return f"""
את/ה עוזר/ת למידה. בנה/י משימות חדשות לסשן למידה בנושא "{subject}"
שאורכו {duration_minutes} דקות. כל משימה קצרה וכוללת את משך הזמן שלה בדקות.
{pending_text}

החזר/י תשובה בפורמט JSON בלבד, במבנה הבא:
{{"tasks": ["משימה 1", "משימה 2"]}}
"""


def _default_plan(subject: str, duration_minutes: int) -> dict:
    part = max(duration_minutes // 3, 1)
    return {
        "tasks": [
            f"חזרה על יסודות {subject} ({part} דק')",
            f"תרגול שאלות ב{subject} ({part} דק')",
            f"סיכום וחידוד נקודות קשות ({max(duration_minutes - 2 * part, 1)} דק')",
        ]
    }


def generate_study_plan(subject: str, duration_minutes: int, pending_tasks: list[str]) -> dict:
    if not API_KEY:
        return _default_plan(subject, duration_minutes)

    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
    payload = {"contents": [{"parts": [{"text": _build_prompt(subject, duration_minutes, pending_tasks)}]}]}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
        text = result["candidates"][0]["content"]["parts"][0]["text"]
        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        plan = json.loads(text)
        if not isinstance(plan.get("tasks"), list) or not plan["tasks"]:
            raise ValueError("empty plan")
        return plan
    except Exception:
        return _default_plan(subject, duration_minutes)
