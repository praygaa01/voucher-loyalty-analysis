"""Run every named query in sql/analysis_queries.sql and save the results."""
import re

from build_database import connect
from config import PROCESSED, SQL


def queries():
    text = (SQL / "analysis_queries.sql").read_text(encoding="utf-8")
    return dict(re.findall(r"-- name: (\w+)\n(.*?);", text, flags=re.S))


def run(name):
    con = connect()
    try:
        return con.execute(queries()[name]).df()
    finally:
        con.close()


def main():
    for name in queries():
        df = run(name)
        df.to_csv(PROCESSED / f"sql_{name}.csv", index=False)
        print(f"  {name}: {len(df)} rows")


if __name__ == "__main__":
    main()
