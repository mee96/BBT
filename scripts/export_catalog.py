#!/usr/bin/env python3
"""One-off, read-only export of the BBT catalog tables to raw JSON.

Reads only the tables in CATALOG_TABLES. Rows are written unchanged:
DECIMAL values as exact strings, BOOLEAN values as 0/1 (as MySQL returns
them), NULL as null. No cleaning happens here; cleanup is done later in
separate, reviewed commits.

Connection settings come from environment variables. Use a read-only account.

    BBT_DB_HOST         required
    BBT_DB_PORT         optional, default 3306
    BBT_DB_NAME         required
    BBT_DB_USER         required (a read-only user is recommended)
    BBT_DB_PASSWORD     required
    BBT_DB_SSL_CA       required, path to the server CA certificate

Usage (from the repository root):

    python3 -I scripts/export_catalog.py [--out data/v1/raw] [--force]

Exit codes: 0 success, 1 configuration or data error, 2 usage error.
"""

import argparse
import datetime
import json
import os
from pathlib import Path
import ssl
import sys
import tempfile
from decimal import Decimal

# Table name -> primary key columns used for a stable row order.
CATALOG_TABLES = {
    "alergenos": ("alergeno_id",),
    "bubbletea": ("bubbletea_id",),
    "bubbletea_alergeno": ("bubbletea_id", "alergeno_id"),
    "bubbletea_tamano": ("bubbletea_id", "tamano_id"),
    "categoria": ("categoria_id",),
    "tamano": ("tamano_id",),
    "tipo_leche": ("tipo_leche_id",),
    "topping": ("topping_id",),
}

# Row counts observed on the production API on 2026-11-25 (/bubbleteas/ returns
# all 55 rows including inactive ones; /categorias/, /toppings, /alergenos).
# Compare all eight export-meta.json tables counts with catalog_counts.sql.
EXPECTED_COUNTS = {
    "alergenos": 5,
    "bubbletea": 55,
    "categoria": 11,
    "topping": 8,
}

ENV_VARS = ("BBT_DB_HOST", "BBT_DB_NAME", "BBT_DB_USER", "BBT_DB_PASSWORD", "BBT_DB_SSL_CA")


class ExportError(Exception):
    """Configuration or data problem. The message never contains secrets."""


def read_config(environ):
    missing = [name for name in ENV_VARS if not environ.get(name)]
    if missing:
        raise ExportError("missing environment variables: " + ", ".join(missing))
    port_text = environ.get("BBT_DB_PORT", "3306")
    try:
        port = int(port_text)
    except ValueError:
        raise ExportError("BBT_DB_PORT must be an integer")
    ca_path = environ["BBT_DB_SSL_CA"]
    if not os.path.isfile(ca_path):
        raise ExportError("BBT_DB_SSL_CA does not point to a file")
    return {
        "host": environ["BBT_DB_HOST"],
        "port": port,
        "database": environ["BBT_DB_NAME"],
        "user": environ["BBT_DB_USER"],
        "password": environ["BBT_DB_PASSWORD"],
        "ssl_ca": ca_path,
    }


def connect(config):
    # Imported here so the pure helpers below can be checked without pymysql.
    import pymysql

    class TLSConnection(pymysql.connections.Connection):
        # PyMySQL 1.1.1 otherwise falls back to plaintext before authentication.
        def _request_authentication(self):
            if not self.server_capabilities & pymysql.constants.CLIENT.SSL:
                raise ExportError("server does not offer TLS")
            return super()._request_authentication()

    connection = TLSConnection(
        host=config["host"],
        port=config["port"],
        user=config["user"],
        password=config["password"],
        database=config["database"],
        charset="utf8mb4",
        ssl=ssl.create_default_context(cafile=config["ssl_ca"]),
        connect_timeout=10,
        read_timeout=60,
        autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
            cursor.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
    except BaseException:
        connection.close()
        raise
    return connection


def serialize_value(value):
    """Convert one database value to a JSON-safe value without changing its meaning."""
    if value is None or isinstance(value, (int, str)):
        return value
    if isinstance(value, Decimal):
        # Exact decimal text, so 4.50 stays "4.50" and no float rounding happens.
        return str(value)
    raise ExportError("unexpected column type: " + type(value).__name__)


def fetch_table(connection, table):
    """Return all rows of one allowlisted table, ordered by primary key."""
    if table not in CATALOG_TABLES:
        raise ExportError("table not in the catalog allowlist")
    order_by = ", ".join("`" + column + "`" for column in CATALOG_TABLES[table])
    query = "SELECT * FROM `" + table + "` ORDER BY " + order_by
    with connection.cursor() as cursor:
        cursor.execute(query)
        columns = [description[0] for description in cursor.description]
        rows = cursor.fetchall()
    return [
        {column: serialize_value(value) for column, value in zip(columns, row)}
        for row in rows
    ]


def check_counts(counts, expected):
    """Return a list of human-readable mismatches. Empty list means all match."""
    problems = []
    for table, wanted in expected.items():
        got = counts.get(table)
        if got != wanted:
            problems.append("%s: expected %d rows, got %s" % (table, wanted, got))
    return problems


def render_json(rows):
    # Pretty-printed, LF line endings, trailing newline, so diffs stay readable.
    return json.dumps(rows, ensure_ascii=False, indent=2) + "\n"


def check_output(out_dir, force):
    dest = Path(out_dir).absolute()
    if not dest.name or ".." in dest.parts or dest.resolve() != dest or dest.is_symlink():
        raise ExportError("unsafe output path")
    if dest.exists():
        if not dest.is_dir():
            raise ExportError("output must be a directory")
        files = list(dest.iterdir())
        if files:
            expected = {name + ".json" for name in CATALOG_TABLES} | {"export-meta.json"}
            if not force or {p.name for p in files} != expected or any(
                p.is_symlink() or not p.is_file() for p in files
            ):
                raise ExportError("refusing to replace anything except a prior export with --force")
            with (dest / "export-meta.json").open(encoding="utf-8") as handle:
                if set(json.load(handle)["tables"]) != set(CATALOG_TABLES):
                    raise ExportError("unrecognized export metadata")
    return dest


def output_state(dest, force):
    """Revalidate the export and detect directory or file replacements across a rename."""
    check_output(dest, force)
    if not dest.exists():
        return None
    directory = dest.lstat()
    files = {}
    for path in dest.iterdir():
        info = path.lstat()
        files[path.name] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
    return directory.st_dev, directory.st_ino, files


def write_raw(out_dir, tables, meta, force):
    dest = check_output(out_dir, force)
    original = output_state(dest, force)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix="." + dest.name + "-") as tmp:
        staging = Path(tmp) / "new"
        staging.mkdir()
        for name, value in {**tables, "export-meta": meta}.items():
            with (staging / (name + ".json")).open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(render_json(value))
        if output_state(dest, force) != original:
            raise ExportError("output changed during export; refusing to replace it")
        if original is not None:
            # Keep the previous export outside the auto-cleaned staging area until publication.
            backup = Path(tempfile.mkdtemp(dir=dest.parent, prefix="." + dest.name + "-"))
            previous = backup / "previous"
            try:
                dest.rename(previous)
                if output_state(previous, force) != original:
                    raise ExportError("output changed during rename; publication aborted")
                staging.rename(dest)
            except BaseException:
                if os.path.lexists(previous):
                    if os.path.lexists(dest):
                        raise ExportError("output occupied; previous files preserved in " + str(previous))
                    previous.rename(dest)
                backup.rmdir()
                raise
            if output_state(previous, force) != original:
                raise ExportError("backup changed; files preserved in " + str(previous))
            for name in (*CATALOG_TABLES, "export-meta"):
                (previous / (name + ".json")).unlink(missing_ok=True)
            previous.rmdir()
            backup.rmdir()
        else:
            staging.rename(dest)


def run(argv, environ):
    parser = argparse.ArgumentParser(description="Export BBT catalog tables as raw JSON (read-only).")
    parser.add_argument("--out", default="data/v1/raw", help="output directory")
    parser.add_argument("--force", action="store_true", help="replace an existing output directory")
    args = parser.parse_args(argv)

    check_output(args.out, args.force)
    config = read_config(environ)
    connection = connect(config)
    try:
        tables = {table: fetch_table(connection, table) for table in CATALOG_TABLES}
    finally:
        connection.close()

    counts = {table: len(rows) for table, rows in tables.items()}
    problems = check_counts(counts, EXPECTED_COUNTS)
    if problems:
        raise ExportError("count check failed: " + "; ".join(problems))

    meta = {
        "exported_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tables": counts,
        "expected_counts_checked": EXPECTED_COUNTS,
    }
    write_raw(args.out, tables, meta, args.force)
    for table in CATALOG_TABLES:
        print("%-20s %d rows" % (table, counts[table]))
    print("written to " + args.out)
    return 0


def main():
    try:
        return run(sys.argv[1:], os.environ)
    except ExportError as error:
        print("export failed: " + str(error), file=sys.stderr)
        return 1
    except SystemExit:
        raise
    except Exception as error:  # Never echo driver messages: they can include connection details.
        print("export failed: unexpected " + type(error).__name__ + " (details withheld)", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
