"""Database helpers: open a connection, and create the tables the first time."""
import os
import re
import sqlite3
from pathlib import Path

# The folder with schema.sql / seed.sql / queries.sql (one level above this file).
DB_DIR = Path(__file__).resolve().parent.parent / "db"


def db_path():
    """Where the database file lives. Read from the DATABASE_PATH environment variable
    each time, so tests (and Docker) can point the app at a different file."""
    return os.environ.get("DATABASE_PATH", "data/transfers.db")


def get_connection():
    """Open a new connection to the database."""
    conn = sqlite3.connect(db_path(), timeout=5)  # wait up to 5s if another request is writing
    conn.row_factory = sqlite3.Row                # lets us read columns by name: row["status"]
    # SQLite ignores foreign keys unless you switch them on for each connection.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(with_sample_data=True):
    """Create the tables (and optionally the sample data) if the database is empty.
    Safe to run twice: the second time it does nothing. Returns True if it created anything."""
    path = Path(db_path())
    path.parent.mkdir(parents=True, exist_ok=True)  # make the folder if it doesn't exist
    conn = get_connection()
    try:
        # Does the 'customers' table already exist?
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='customers'"
        ).fetchone()
        if exists:
            return False
        conn.executescript((DB_DIR / "schema.sql").read_text())   # build the tables
        if with_sample_data:
            conn.executescript((DB_DIR / "seed.sql").read_text()) # add the example rows
        conn.commit()
        return True
    finally:
        conn.close()


def load_queries():
    """Read db/queries.sql and return a list of (title, sql) pairs, one per query.
    Lines starting with '--' are comments and are ignored (so a ';' inside a comment is harmless).
    A query ends at the line that ends with ';'. The title is the '-- (a) ...' comment above it."""
    queries, title, lines = [], "", []
    for line in (DB_DIR / "queries.sql").read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            if re.match(r"--\s*\([a-z]\)", stripped):   # a title line such as '-- (a) PENDING ...'
                title = stripped
            continue
        lines.append(line)
        if stripped.endswith(";"):
            queries.append((title, "\n".join(lines).strip().rstrip(";")))
            lines = []
    return queries
