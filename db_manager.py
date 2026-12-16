import re
from contextlib import contextmanager

from mysql.connector import connect

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _ident(name):
    if not IDENTIFIER.match(name):
        raise ValueError(f"invalid identifier: {name}")
    return name


class DatabaseManager:
    """Thin MySQL wrapper. Every operation uses its own short-lived connection,
    so it is safe to call from several server threads. Values are always passed
    as query parameters."""

    def __init__(self, host, user, password, database=None):
        self.host = host
        self.user = user
        self.password = password
        self.database = database

    @contextmanager
    def _cursor(self):
        kwargs = dict(host=self.host, user=self.user, password=self.password)
        if self.database:
            kwargs["database"] = self.database
        conn = connect(**kwargs)
        try:
            cursor = conn.cursor(dictionary=True)
            yield cursor
            conn.commit()
        finally:
            conn.close()

    def show_databases(self):
        with self._cursor() as cur:
            cur.execute("SHOW DATABASES")
            return [list(row.values())[0] for row in cur.fetchall()]

    def create_database(self, name):
        with self._cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS {_ident(name)}")

    def show_tables(self):
        with self._cursor() as cur:
            cur.execute("SHOW TABLES")
            return [list(row.values())[0] for row in cur.fetchall()]

    def get_columns(self, table_name):
        with self._cursor() as cur:
            cur.execute(f"SHOW COLUMNS FROM {_ident(table_name)}")
            return [row["Field"] for row in cur.fetchall()]

    def create_table(self, table_name, params):
        with self._cursor() as cur:
            cur.execute(f"CREATE TABLE IF NOT EXISTS {_ident(table_name)} {params}")

    def delete_table(self, table_name):
        with self._cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {_ident(table_name)}")

    def next_id(self, table_name, id_column):
        with self._cursor() as cur:
            cur.execute(f"SELECT COALESCE(MAX({_ident(id_column)}), 0) + 1 AS next_id FROM {_ident(table_name)}")
            return int(cur.fetchone()["next_id"])

    def insert_row(self, table_name, columns, values):
        placeholders = ", ".join(["%s"] * len(columns))
        cols = ", ".join(_ident(c) for c in columns)
        with self._cursor() as cur:
            cur.execute(f"INSERT INTO {_ident(table_name)} ({cols}) VALUES ({placeholders})", list(values))

    def get_all_rows(self, table_name):
        with self._cursor() as cur:
            cur.execute(f"SELECT * FROM {_ident(table_name)}")
            return cur.fetchall()

    def get_rows_with_value(self, table_name, column_name, column_value):
        with self._cursor() as cur:
            cur.execute(
                f"SELECT * FROM {_ident(table_name)} WHERE {_ident(column_name)} = %s",
                (column_value,),
            )
            return cur.fetchall()

    def update_row(self, table_name, key_column, key_value, columns, values):
        set_clause = ", ".join(f"{_ident(c)} = %s" for c in columns)
        with self._cursor() as cur:
            cur.execute(
                f"UPDATE {_ident(table_name)} SET {set_clause} WHERE {_ident(key_column)} = %s",
                list(values) + [key_value],
            )

    def delete_row(self, table_name, column_name, column_value):
        with self._cursor() as cur:
            cur.execute(
                f"DELETE FROM {_ident(table_name)} WHERE {_ident(column_name)} = %s",
                (column_value,),
            )
