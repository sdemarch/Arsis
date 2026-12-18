"""Run Liquibase on PostgreSQL with the selected environment profile.

Reads MIGRATION_DATABASE_URL (or another variable with --url-var) from the
environment, or else from the profile (ARSIS_ENV_FILE, default .env.local), and
passes it to Liquibase as JDBC URL, username and password, so no credentials end
up in files or command history.

Requires Java 17+: set ARSIS_JAVA_HOME (or JAVA_HOME) to a suitable JDK.

Usage:
    py -3.14 scripts/liquibase_pg.py update
    py -3.14 scripts/liquibase_pg.py status --url-var TEST_MIGRATION_DATABASE_URL
    $env:ARSIS_ENV_FILE = ".env.neon-dev"; py -3.14 scripts/liquibase_pg.py update
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATABASE_DIR = ROOT / "database"
JDBC_PARAMS = {"sslmode": "sslmode", "channel_binding": "channelBinding"}


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def to_jdbc(url: str) -> tuple[str, str, str]:
    parts = urlsplit(url)
    if parts.scheme not in {"postgresql", "postgres"}:
        sys.exit(f"Not a PostgreSQL URL (scheme {parts.scheme!r})")
    query = {JDBC_PARAMS.get(k, k): v for k, v in parse_qsl(parts.query)}
    host = parts.hostname or "localhost"
    port = f":{parts.port}" if parts.port else ""
    jdbc = f"jdbc:postgresql://{host}{port}{parts.path}"
    if query:
        jdbc += "?" + urlencode(query)
    return jdbc, unquote(parts.username or ""), unquote(parts.password or "")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", nargs="+", help="Liquibase command and arguments")
    parser.add_argument("--url-var", default="MIGRATION_DATABASE_URL")
    args = parser.parse_args()

    profile = ROOT / os.environ.get("ARSIS_ENV_FILE", ".env.local")
    # A real environment variable wins (containers, CI); otherwise read the profile.
    url = os.environ.get(args.url_var)
    if not url:
        if not profile.is_file():
            sys.exit(f"{args.url_var} not set and profile not found: {profile}")
        url = read_env(profile).get(args.url_var)
    if not url:
        sys.exit(f"{args.url_var} not set in {profile.name}")
    jdbc, user, password = to_jdbc(url)

    liquibase = shutil.which("liquibase.bat" if os.name == "nt" else "liquibase")
    if liquibase is None:
        sys.exit("Liquibase not found on PATH")
    env = os.environ.copy()
    if os.name == "nt":
        # liquibase.bat uses find.exe; under Git Bash a Unix `find` would shadow it.
        system32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
        env["PATH"] = f"{system32}{os.pathsep}{env.get('PATH', '')}"
    if java_home := os.environ.get("ARSIS_JAVA_HOME"):
        env["JAVA_HOME"] = java_home
    # Credentials through Liquibase environment variables, not the command line.
    env["LIQUIBASE_COMMAND_URL"] = jdbc
    env["LIQUIBASE_COMMAND_USERNAME"] = user
    env["LIQUIBASE_COMMAND_PASSWORD"] = password

    print(f"{args.url_var} | {jdbc} as {user}", flush=True)
    result = subprocess.run(
        [
            liquibase,
            # The JDBC driver is picked up from database/liquibase_libs (lpm install).
            "--changelog-file=changelog-pg/db.changelog-master.yaml",
            "--show-banner=false",
            *args.command,
        ],
        cwd=DATABASE_DIR,
        env=env,
        check=False,
    )
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
