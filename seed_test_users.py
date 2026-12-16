"""Prepares the database for the multi-client test: the "existing" users (credentials 0-4) are created with a
first session, and the "new" users (credentials 5-6) are removed so they register again in every test."""

from client_gui import read_credentials
from constants import BASE_DIR, DB_CONFIG
from db_manager import DatabaseManager
from service import StudyService, hash_username

EXISTING = range(0, 5)
NEW = range(5, 7)


def username_of(i):
    return read_credentials(BASE_DIR / f"credentials_{i}.txt")[0]


def delete_user(db, username):
    for client in db.get_rows_with_value("clients", "username", hash_username(username)):
        for session in db.get_rows_with_value("sessions", "client_id", client["client_id"]):
            db.delete_row("tasks", "session_id", session["session_id"])
            db.delete_row("sessions", "session_id", session["session_id"])
        db.delete_row("clients", "client_id", client["client_id"])


def main():
    db = DatabaseManager(DB_CONFIG["host"], DB_CONFIG["user"], DB_CONFIG["password"], DB_CONFIG["database"])
    service = StudyService(db)

    for i in list(EXISTING) + list(NEW):
        delete_user(db, username_of(i))

    for i in EXISTING:
        username, password = read_credentials(BASE_DIR / f"credentials_{i}.txt")
        client_id = service.register(username, password)["client_id"]
        session = service.new_session(client_id, "מתמטיקה", 30)
        service.complete_task(client_id, session["tasks"][0]["task_id"])
        print(f"created existing user {username} with one session")
    print("new users removed:", [username_of(i) for i in NEW])


if __name__ == "__main__":
    main()
