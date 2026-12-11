"""Run with:  python -m app.run_queries
Prints the results of the three queries in db/queries.sql as simple tables (handy for the demo)."""
from .db import get_connection, load_queries


def main():
    conn = get_connection()
    for title, sql in load_queries():
        cursor = conn.execute(sql)
        rows = cursor.fetchall()
        print(f"\n{title}")
        if not rows:
            print("(no rows)")
            continue
        headers = [d[0] for d in cursor.description]
        # width of each column = the longest value in it (or its header)
        widths = [max(len(h), *(len(str(r[i])) for r in rows)) for i, h in enumerate(headers)]
        print("  ".join(h.ljust(w) for h, w in zip(headers, widths)))
        print("  ".join("-" * w for w in widths))
        for r in rows:
            print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
    conn.close()


if __name__ == "__main__":
    main()
