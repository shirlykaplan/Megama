"""Run once: removes the tables of the old project and creates the StudyFlow database and tables."""

from constants import DB_CONFIG, LEGACY_DB_NAME
from create_tables import create_all_tables, drop_old_tables
from db_manager import DatabaseManager


def main():
    host, user, password = DB_CONFIG["host"], DB_CONFIG["user"], DB_CONFIG["password"]
    if not password:
        print("STUDYFLOW_DB_PASSWORD is not set. Copy .env.example to .env and fill it in.")
        return

    legacy = DatabaseManager(host, user, password, LEGACY_DB_NAME)
    dropped = drop_old_tables(legacy)
    print("Dropped old tables:", dropped or "none found")

    DatabaseManager(host, user, password).create_database(DB_CONFIG["database"])
    db = DatabaseManager(host, user, password, DB_CONFIG["database"])
    create_all_tables(db)
    print("Tables in", DB_CONFIG["database"], ":", db.show_tables())


if __name__ == "__main__":
    main()
