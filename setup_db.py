"""Run once: creates the StudyFlow database and tables."""

from constants import DB_CONFIG
from create_tables import create_all_tables
from db_manager import DatabaseManager


def main():
    host, user, password = DB_CONFIG["host"], DB_CONFIG["user"], DB_CONFIG["password"]
    if not password:
        print("STUDYFLOW_DB_PASSWORD is not set. Copy .env.example to .env and fill it in.")
        return

    DatabaseManager(host, user, password).create_database(DB_CONFIG["database"])
    db = DatabaseManager(host, user, password, DB_CONFIG["database"])
    create_all_tables(db)
    print("Tables in", DB_CONFIG["database"], ":", db.show_tables())


if __name__ == "__main__":
    main()
