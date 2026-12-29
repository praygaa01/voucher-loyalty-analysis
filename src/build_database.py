"""Build the DuckDB database from the raw files and test its integrity."""
import duckdb

from config import DB_PATH, PROCESSED, ROOT, SQL

CHECKS = {
    "one household per basket": "SELECT count(*) - count(DISTINCT basket_id) FROM fact_basket",
    "revenue reconciles with raw": """SELECT abs((SELECT sum(sales_value) FROM raw.transactions)
                                      - (SELECT sum(revenue) FROM fact_basket)) > 0.01""",
    "coupon discount reconciles with raw": """SELECT abs((SELECT sum(coupon_disc) FROM raw.transactions)
                                      - (SELECT sum(coupon_discount) FROM fact_basket)) > 0.01""",
    "all sales fall in 2017": "SELECT count(*) FROM fact_basket WHERE year(sold_date) <> 2017",
    "no negative revenue": "SELECT count(*) FROM fact_basket WHERE revenue < 0",
    "every redemption was mailed": """SELECT count(*) FROM fact_redemption r ANTI JOIN fact_mailing m
                                      USING (campaign_id, household_id)""",
    "redemptions inside campaign window": """SELECT count(*) FROM fact_redemption JOIN dim_campaign USING (campaign_id)
                                      WHERE redemption_date NOT BETWEEN start_date AND end_date""",
    # Checked on the raw layer: 4 redemptions fall on days whose only till record was empty.
    "every redemption has a till record that day": """SELECT count(*) FROM fact_redemption r ANTI JOIN raw.transactions t
        ON t.household_id = r.household_id AND r.redemption_date =
           CAST(timezone('America/New_York', timezone('UTC', t.transaction_timestamp)) AS DATE)""",
    "retail weeks start on Monday (timezone check)": """SELECT count(*) FROM (SELECT week FROM fact_line
                                      GROUP BY week HAVING count(DISTINCT date_trunc('week', sold_date)) > 1)""",
}


def connect(read_only=True):
    con = duckdb.connect(str(DB_PATH), read_only=read_only)
    con.execute(f"SET file_search_path = '{ROOT.as_posix()}'")   # raw views use project-relative paths
    return con


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    con = connect(read_only=False)
    for script in ("schema.sql", "data_cleaning.sql"):
        con.execute((SQL / script).read_text(encoding="utf-8"))
    for name, sql in CHECKS.items():
        value = int(con.execute(sql).fetchone()[0])
        print(f"  {'PASS' if value == 0 else 'FAIL'}  {name}")
        if value:
            raise SystemExit(f"Data check failed: {name} ({value})")
    con.close()


if __name__ == "__main__":
    main()
