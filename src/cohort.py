"""Cohort retention.

Two caveats shape this analysis.
1. The data starts on 1 Jan 2017 and holds only households that were already frequent
   shoppers, so the January "cohort" is mostly EXISTING customers. Only later
   cohorts look like new arrivals, and they are small.
2. A household that stays longer has more chances to be mailed. Comparing "ever mailed" with
   "never mailed" is therefore unfair (immortal-time bias). Instead, exposure is fixed in
   the first half of the year and retention is measured afterwards, in the fourth quarter.
"""
import numpy as np
import pandas as pd

from build_database import connect
from config import PROCESSED, SEED
from incrementality import overlap_weights


def cohort_table():
    con = connect()
    df = con.execute("""
        WITH a AS (SELECT DISTINCT household_id, date_trunc('month', sold_date)::DATE AS month FROM fact_basket)
        SELECT h.cohort_month, date_diff('month', h.cohort_month, a.month) AS months_since,
               count(*) AS active FROM a JOIN dim_household h USING (household_id)
        GROUP BY ALL ORDER BY 1, 2""").df()
    con.close()
    size = df[df.months_since == 0].set_index("cohort_month").active
    df["cohort_size"] = df.cohort_month.map(size)
    df["retention"] = df.active / df.cohort_size
    return df


def monthly_loyalty():
    """Month-to-month retention and the share of active households with 2+ trips."""
    con = connect()
    df = con.execute("""
        WITH a AS (SELECT household_id, date_trunc('month', sold_date)::DATE AS month, count(*) AS trips
                   FROM fact_basket GROUP BY ALL)
        SELECT a.month, count(*) AS active, avg(CASE WHEN a.trips >= 2 THEN 1.0 ELSE 0 END) AS repeat_rate,
               count(n.household_id) / count(*)::DOUBLE AS next_month_retention
        FROM a LEFT JOIN a n ON n.household_id = a.household_id AND n.month = a.month + INTERVAL 1 MONTH
        GROUP BY 1 ORDER BY 1""").df()
    con.close()
    df.loc[df.month == df.month.max(), "next_month_retention"] = np.nan   # January 2018 not observed
    return df


def promo_retention():
    """Households active 2 Jan - 5 Feb, split by whether a campaign starting 8 Feb - 30 Jun reached them."""
    con = connect()
    df = con.execute("""
        WITH base AS (
            SELECT household_id, sum(revenue_ex_fuel) AS spend, count(*) AS trips, sum(voucher_basket) AS vouchers,
                   count(DISTINCT date_trunc('week', sold_date)) AS weeks_active
            FROM fact_basket WHERE sold_date BETWEEN '2017-01-02' AND '2017-02-05' GROUP BY 1),
        mailed AS (SELECT DISTINCT household_id FROM fact_mailing JOIN dim_campaign USING (campaign_id)
                   WHERE start_date BETWEEN '2017-02-08' AND '2017-06-30'),
        act AS (SELECT DISTINCT household_id, month(sold_date) AS m FROM fact_basket)
        SELECT b.*, (mailed.household_id IS NOT NULL) AS mailed,
               count(*) FILTER (WHERE act.m = 7) AS m7, count(*) FILTER (WHERE act.m = 8) AS m8,
               count(*) FILTER (WHERE act.m = 9) AS m9, count(*) FILTER (WHERE act.m = 10) AS m10,
               count(*) FILTER (WHERE act.m = 11) AS m11, count(*) FILTER (WHERE act.m = 12) AS m12
        FROM base b LEFT JOIN mailed USING (household_id) LEFT JOIN act USING (household_id)
        GROUP BY ALL ORDER BY household_id""").df()
    con.close()
    df["q4"] = df[["m10", "m11", "m12"]].max(axis=1)
    return df


def promo_retention_results(n_boot=500):
    df = promo_retention()

    def gaps(d):
        t = d.mailed.to_numpy()
        x = np.column_stack([np.log1p(d.spend), np.sqrt(d.spend.clip(0)), np.log1p(d.trips),
                             np.log1p(d.vouchers), d.weeks_active])
        w = overlap_weights(x, t)
        out = []
        for col in ("m7", "m8", "m9", "m10", "m11", "m12", "q4"):
            y = d[col].to_numpy(float)
            out.append((y[t].mean(), y[~t].mean(),
                        np.average(y[t], weights=w[t]), np.average(y[~t], weights=w[~t])))
        return np.array(out)

    point = gaps(df)
    rng = np.random.default_rng(SEED)
    boot = np.array([gaps(df.iloc[rng.integers(0, len(df), len(df))]) for _ in range(n_boot)])
    adj = boot[:, :, 2] - boot[:, :, 3]
    res = pd.DataFrame(point, columns=["mailed_raw", "not_mailed_raw", "mailed_adjusted", "not_mailed_adjusted"])
    res.insert(0, "period", ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Q4 (any purchase)"])
    res["raw_gap"] = res.mailed_raw - res.not_mailed_raw
    res["adjusted_gap"] = res.mailed_adjusted - res.not_mailed_adjusted
    res["ci_low"], res["ci_high"] = np.percentile(adj, [2.5, 97.5], axis=0)
    res["n_mailed"], res["n_not_mailed"] = int(df.mailed.sum()), int((~df.mailed).sum())
    return res


def main():
    for name, df in (("cohort_retention", cohort_table()), ("monthly_loyalty", monthly_loyalty()),
                     ("promo_retention", promo_retention_results())):
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
        print(f"\n{name}\n{df.head(12).to_string(index=False)}")


if __name__ == "__main__":
    main()
