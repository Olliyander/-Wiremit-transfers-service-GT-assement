"""Run with:  python -m app.init_db   (creates the database + sample data if missing)"""
from .db import db_path, init_db

if __name__ == "__main__":
    created = init_db()
    print(f"Created {db_path()} with sample data" if created else f"{db_path()} already set up")
