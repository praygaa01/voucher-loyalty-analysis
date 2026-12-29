"""RFM segmentation: score every household on Recency, Frequency and Monetary value.

Each measure is split into five equal-sized groups (5 = best). R is used alone;
F and M are averaged because they are strongly correlated.
"""
import numpy as np
import pandas as pd

from build_database import connect
from config import PROCESSED, SNAPSHOT

ORDER = ["Champions", "Loyal Customers", "Potential Loyalists", "New Customers",
         "At Risk", "Hibernating", "Lost Customers"]
NEW_SINCE = "2017-10-01"      # first purchase in the final quarter


def quintile(values, higher_is_better=True):
    ranks = values.rank(method="first", ascending=higher_is_better)
    return pd.qcut(ranks, 5, labels=[1, 2, 3, 4, 5]).astype(int)


def segment(r, fm, is_new):
    """Rules are read top to bottom; the first match wins."""
    return np.select(
        [is_new,
         (r >= 4) & (fm >= 4),
         (r >= 3) & (fm >= 3),
         (r >= 3),
         (fm >= 3),
         (r == 2)],
        ["New Customers", "Champions", "Loyal Customers", "Potential Loyalists",
         "At Risk", "Hibernating"],
        default="Lost Customers")


def build():
    con = connect()
    h = con.execute("SELECT * FROM dim_household ORDER BY household_id").df()
    con.close()
    h["recency_days"] = (pd.Timestamp(SNAPSHOT) - pd.to_datetime(h.last_purchase)).dt.days
    h["r_score"] = quintile(h.recency_days, higher_is_better=False)
    h["f_score"] = quintile(h.trips)
    h["m_score"] = quintile(h.revenue)
    h["fm_score"] = (h.f_score + h.m_score) / 2
    h["is_new"] = pd.to_datetime(h.first_purchase) >= NEW_SINCE
    h["segment"] = segment(h.r_score, h.fm_score, h.is_new)
    return h


def summarise(h):
    s = h.groupby("segment").agg(
        households=("household_id", "count"), revenue=("revenue", "sum"),
        avg_revenue=("revenue", "mean"), avg_trips=("trips", "mean"),
        median_recency_days=("recency_days", "median"),
        mailed_share=("campaigns_received", lambda x: (x > 0).mean()))
    s["avg_basket"] = h.groupby("segment").revenue.sum() / h.groupby("segment").trips.sum()
    s["revenue_share"] = s.revenue / s.revenue.sum()
    mailed = h[h.campaigns_received > 0]
    s["redeemer_share_of_mailed"] = mailed.groupby("segment").redemptions.apply(lambda x: (x > 0).mean())
    return s.reindex(ORDER).reset_index()


def discounts_by_segment(h):
    """Who receives the discounts? Loyalty-card price cuts versus vouchers."""
    con = connect()
    b = con.execute("""SELECT household_id, sum(revenue) AS spend, sum(loyalty_discount) AS loyalty_discount,
                              sum(coupon_discount) AS coupon_discount, sum(voucher_basket) AS voucher_trips,
                              count(*) AS n FROM fact_basket GROUP BY 1""").df()
    con.close()
    s = b.merge(h[["household_id", "segment"]]).groupby("segment")[
        ["spend", "loyalty_discount", "coupon_discount", "voucher_trips", "n"]].sum()
    s["loyalty_discount_share"] = s.loyalty_discount / s.loyalty_discount.sum()
    s["coupon_discount_share"] = s.coupon_discount / s.coupon_discount.sum()
    s["voucher_trip_share"] = s.voucher_trips / s.n
    return s.drop(columns="n").reindex(ORDER).reset_index()


def main():
    h = build()
    discounts_by_segment(h).to_csv(PROCESSED / "discounts_by_segment.csv", index=False)
    h.to_csv(PROCESSED / "rfm_households.csv", index=False)
    s = summarise(h)
    s.to_csv(PROCESSED / "rfm_segment_summary.csv", index=False)
    print(s.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
