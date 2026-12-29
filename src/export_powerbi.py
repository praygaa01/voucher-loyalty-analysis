"""Export small, tidy CSV tables for Power BI (star schema plus result tables)."""
import pandas as pd

from build_database import connect
from config import POWERBI, PROCESSED
from rfm import ORDER


def read(name):
    return pd.read_csv(PROCESSED / f"{name}.csv")


def main():
    POWERBI.mkdir(parents=True, exist_ok=True)
    con = connect()
    sql = lambda q: con.execute(q).df()
    out = {}
    out["dim_date"] = sql("""SELECT date, month_no, month_name, week_start, weekday, weekday_no FROM dim_date ORDER BY 1""")
    out["dim_campaign"] = sql("""SELECT campaign_id, 'Campaign ' || campaign_id AS campaign_name, campaign_type,
        start_date, end_date, duration_days, CASE WHEN fully_observed THEN 'Yes' ELSE 'No' END AS fully_observed
        FROM dim_campaign ORDER BY 1""")
    out["fact_basket"] = sql("""SELECT basket_id, household_id, sold_date AS date, round(revenue, 2) AS revenue, items,
        round(loyalty_discount, 2) AS loyalty_discount, round(coupon_discount, 2) AS coupon_discount,
        CASE voucher_basket WHEN 1 THEN 'Voucher used' ELSE 'No voucher' END AS basket_type,
        CASE in_campaign WHEN 1 THEN 'Campaign active' ELSE 'No campaign' END AS campaign_period
        FROM fact_basket ORDER BY basket_id""")
    out["fact_mailing"] = sql("SELECT campaign_id, household_id, redemptions, redeemed FROM fact_mailing ORDER BY 1, 2")
    out["fact_household_month"] = sql("""
        WITH a AS (SELECT household_id, date_trunc('month', sold_date)::DATE AS month, count(*) AS trips FROM fact_basket GROUP BY ALL)
        SELECT a.household_id, a.month, a.trips, CAST(a.trips >= 2 AS INTEGER) AS repeat_buyer,
               CASE WHEN a.month < DATE '2017-12-01' THEN CAST(n.household_id IS NOT NULL AS INTEGER) END AS retained_next_month
        FROM a LEFT JOIN a n ON n.household_id = a.household_id AND n.month = a.month + INTERVAL 1 MONTH ORDER BY 1, 2""")
    out["fact_household_month"]["retained_next_month"] = out["fact_household_month"].retained_next_month.astype("Int64")
    con.close()

    h = read("rfm_households")
    h["segment_order"] = h.segment.map({s: i + 1 for i, s in enumerate(ORDER)})
    out["dim_household"] = h[["household_id", "segment", "segment_order", "promo_group", "r_score", "f_score", "m_score",
                              "recency_days", "age", "income", "household_size"]]

    c = read("cohort_retention")
    c = c[c.cohort_size >= 40].copy()
    month = pd.to_datetime(c.cohort_month)
    c["cohort"] = month.dt.strftime("%b %Y") + " (n=" + c.cohort_size.astype(str) + ")"
    c["cohort_order"] = month.dt.month
    out["res_cohort"] = c[["cohort", "cohort_order", "months_since", "active", "cohort_size"]]

    m = read("incrementality_main")
    p = m[(m.control_group == "Unmailed, no other campaign") & (m.campaign == "Pooled")].set_index("metric")
    steps = [("1. Before launch, all households", "raw_gap_baseline"), ("2. During campaign, matched", "level_gap_during"),
             ("3. Change since launch, matched (lift)", "lift_spend")]
    out["res_lift"] = pd.DataFrame([(n, i + 1, *p.loc[k, ["estimate", "ci_low", "ci_high"]]) for i, (n, k) in enumerate(steps)],
                                   columns=["comparison", "step", "usd_per_week", "ci_low", "ci_high"]).round(2)

    e = read("event_study").melt(["week", "window"], ["mailed", "not_mailed"], "group", "spend")
    e["group"] = e.group.map({"mailed": "Mailed", "not_mailed": "Not mailed"})
    out["res_event_study"] = e.round(3)

    r = read("sql_redemption_already_buying")
    a = pd.concat([pd.DataFrame({"coupon_scope": r.coupon_scope, "buyer_status": s, "redemption_share": v}) for s, v in
                   (("Already buying", r.already_buying), ("New to the product", 1 - r.already_buying))])
    a["coupon_scope"] = a.coupon_scope.str.replace(r" \(.*", "", regex=True)
    out["res_already_buying"] = a

    q = read("promo_retention")
    q = pd.concat([pd.DataFrame({"period": q.period, "period_order": q.index + 1, "group": g, "retention": q[col]})
                   for g, col in (("Mailed", "mailed_adjusted"), ("Not mailed", "not_mailed_adjusted"))])
    out["res_promo_retention"] = q[q.period.str.len() == 3]

    for name, df in out.items():
        df.to_csv(POWERBI / f"{name}.csv", index=False)
        print(f"  {name}: {len(df):,} rows")


if __name__ == "__main__":
    main()
