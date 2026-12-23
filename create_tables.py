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


def create_all_tables(db_manager):
    for name, params in TABLES.items():
        db_manager.create_table(name, params)
