"""Create the Arsis PostgreSQL roles and databases. Idempotent.

Run once per server (local PostgreSQL or a Neon branch) with an administrative
connection. Passwords come from the environment, never from the repository.

Environment (process first, then the profile ARSIS_ENV_FILE or .env.local, then .env):
    PG_ADMIN_URL             admin connection, e.g. postgresql://postgres:pw@localhost:5432/postgres
    ARSIS_OWNER_PASSWORD     owner of schema and tables; used by Liquibase
    ARSIS_APP_PASSWORD       API role, subject to row-level security
    ARSIS_PLATFORM_PASSWORD  provisioning and super-admin role

Usage (PowerShell):
    # local PostgreSQL, databases arsis and arsis_test
    $env:PG_ADMIN_URL = "postgresql://postgres:...@localhost:5432/postgres"
    py -3.14 scripts/pg_bootstrap.py

    # Neon branch checked out in .env (neon checkout <branch>)
    $env:ARSIS_ENV_FILE = ".env.neon-dev"
    py -3.14 scripts/pg_bootstrap.py --admin-url-var DATABASE_URL_UNPOOLED --database arsis
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import psycopg
from psycopg import sql

ROLES = {
    "arsis_owner": "ARSIS_OWNER_PASSWORD",
    "arsis_app": "ARSIS_APP_PASSWORD",
    "arsis_platform": "ARSIS_PLATFORM_PASSWORD",
}
DEFAULT_DATABASES = ("arsis", "arsis_test")


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        sys.exit(f"Missing environment variable {name}")
    return value


def ensure_roles(conn: psycopg.Connection) -> None:
    for role, env_name in ROLES.items():
        password = require(env_name)
        exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
        if exists:
            # Non-superusers (Neon) may not touch SUPERUSER & co. even to the same value.
            statement = "ALTER ROLE {} WITH LOGIN PASSWORD {}"
        else:
            statement = ("CREATE ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                         "NOBYPASSRLS PASSWORD {}")
        conn.execute(
            sql.SQL(statement).format(sql.Identifier(role), sql.Literal(password))
        )
        unsafe = conn.execute(
            "SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls "
            "FROM pg_roles WHERE rolname = %s",
            (role,),
        ).fetchone()
        if unsafe and unsafe[0]:
            sys.exit(f"role {role} has SUPERUSER/CREATEDB/CREATEROLE/BYPASSRLS: fix it manually")
        print(f"role {role}: {'password updated' if exists else 'created'}")


def allow_owner_assignment(conn: psycopg.Connection) -> None:
    """Let a non-superuser admin (e.g. neondb_owner on Neon) assign arsis_owner as owner.

    Since PostgreSQL 16 the creator of a role holds ADMIN on it but not SET, and
    CREATE/ALTER DATABASE ... OWNER requires SET. INHERIT FALSE keeps the admin
    from silently using arsis_owner's privileges.
    """

    is_superuser = conn.execute(
        "SELECT rolsuper FROM pg_roles WHERE rolname = current_user"
    ).fetchone()
    if is_superuser and is_superuser[0]:
        return
    conn.execute("GRANT arsis_owner TO CURRENT_USER WITH SET TRUE, INHERIT FALSE")
    print("admin: may SET ROLE arsis_owner (no inherit)")


def ensure_database(conn: psycopg.Connection, name: str) -> None:
    exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
    if exists:
        conn.execute(
            sql.SQL("ALTER DATABASE {} OWNER TO arsis_owner").format(sql.Identifier(name))
        )
        print(f"database {name}: exists, owner set")
    else:
        conn.execute(
            sql.SQL("CREATE DATABASE {} OWNER arsis_owner").format(sql.Identifier(name))
        )
        print(f"database {name}: created")


def configure_database(admin_url: str, name: str) -> None:
    with psycopg.connect(admin_url, dbname=name, autocommit=True) as conn:
        conn.execute(
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(name))
        )
        for role in ROLES:
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(name), sql.Identifier(role)
                )
            )
        # Since PostgreSQL 15 schema public belongs to pg_database_owner, i.e. arsis_owner.
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        conn.execute("GRANT USAGE ON SCHEMA public TO arsis_app, arsis_platform")
    print(f"database {name}: grants configured")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database", action="append", dest="databases")
    parser.add_argument(
        "--admin-url-var",
        default="PG_ADMIN_URL",
        help="variable holding the admin URL; on Neon use DATABASE_URL_UNPOOLED from .env",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    profile = root / os.environ.get("ARSIS_ENV_FILE", ".env.local")
    # First value wins (setdefault): process env, then the profile, then .env.
    # Without files (CI) everything comes from the process environment.
    load_dotenv(profile)
    load_dotenv(root / ".env")
    admin_url = require(args.admin_url_var)
    print(f"profile: {profile.name if profile.is_file() else '(environment only)'}")
    databases = args.databases or list(DEFAULT_DATABASES)

    with psycopg.connect(admin_url, autocommit=True) as conn:
        ensure_roles(conn)
        allow_owner_assignment(conn)
        for name in databases:
            ensure_database(conn, name)
    for name in databases:
        configure_database(admin_url, name)


if __name__ == "__main__":
    main()
