"""מריצים פעם אחת: שואל את המפתח ואת סיסמת MySQL ושומר אותם בקובץ .env"""

from pathlib import Path

ENV_PATH = Path(__file__).resolve().parent / ".env"


def main():
    values = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.startswith("#"):
                name, value = line.split("=", 1)
                values[name.strip()] = value.strip()

    print("Paste with right-click (or Ctrl+V), then press Enter. Press Enter alone to skip.")
    for name, title in (("GEMINI_API_KEY", "Gemini API key"), ("STUDYFLOW_DB_PASSWORD", "MySQL password")):
        answer = input(f"{title}: ").strip()
        if answer:
            values[name] = answer

    ENV_PATH.write_text("".join(f"{n}={v}\n" for n, v in values.items()), encoding="utf-8")
    print("Saved to .env")


if __name__ == "__main__":
    main()
