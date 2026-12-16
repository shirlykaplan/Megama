TABLES = {
    "clients": (
        "(client_id INT, client_ip VARCHAR(45), client_port INT, client_ddos_status VARCHAR(20), "
        "username VARCHAR(64),password_hash VARCHAR(64), salt VARCHAR(32), created_at DATETIME)"
    ),
    "sessions": (
        "(session_id INT, client_id INT, subject VARCHAR(100), duration_minutes INT, created_at DATETIME)"
    ),
    "tasks": (
        "(task_id INT, session_id INT, description VARCHAR(255), is_completed TINYINT(1))"
    ),
}

LEGACY_TABLES = ("decrypted_media", "media_menu", "clients")
LEGACY_CLIENTS_MARKER = "ddos_status"


def create_all_tables(db_manager):
    for name, params in TABLES.items():
        db_manager.create_table(name, params)


def drop_old_tables(legacy_db_manager):
    """Drops the tables of the previous (summer) project from the database it used.
    An existing `clients` table is dropped only if it has the old column layout."""
    existing = legacy_db_manager.show_tables()
    dropped = []
    for name in LEGACY_TABLES:
        if name not in existing:
            continue
        if name == "clients" and LEGACY_CLIENTS_MARKER not in legacy_db_manager.get_columns("clients"):
            continue
        legacy_db_manager.delete_table(name)
        dropped.append(name)
    return dropped
