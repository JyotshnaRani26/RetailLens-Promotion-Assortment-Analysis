"""Local connection check. Never pass credentials on the command line."""
import argparse
import getpass
import os
import sys
from pathlib import Path

import psycopg
from dotenv import dotenv_values


def check(prompt=False):
    settings = dotenv_values(Path(__file__).resolve().parents[1] / ".env", interpolate=False)
    port = int(os.getenv("PGPORT") or settings.get("PGPORT") or 5432)
    if prompt and not sys.stdin.isatty():
        raise RuntimeError("Use an interactive terminal.")
    password = getpass.getpass("Project password: ") if prompt else None
    with psycopg.connect(host="localhost", hostaddr="127.0.0.1", port=port,
                         dbname="retaillens", user="retaillens_app",
                         password=password, connect_timeout=5) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        row = conn.execute("""
            SELECT current_database(), current_user, current_setting('server_version'),
                   rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls,
                   has_database_privilege(current_database(), 'CREATE,TEMP'),
                   (SELECT count(*) FROM pg_namespace
                    WHERE nspname IN ('raw','staging','analytics')
                    AND has_schema_privilege(oid,'USAGE')
                    AND NOT has_schema_privilege(oid,'CREATE'))
            FROM pg_roles WHERE rolname=current_user
        """).fetchone()
        if not row or row[:2] != ("retaillens", "retaillens_app") or row[3:] != (False, False, 3):
            raise RuntimeError("Unexpected role, database or schema privileges.")
        return row[2]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", action="store_true")
    try:
        print("Verified PostgreSQL", check(parser.parse_args().prompt))
    except psycopg.Error as exc:
        print("Connection failed.", exc.sqlstate or "Check listener and authentication.")
        sys.exit(1)
