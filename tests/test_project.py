"""Sanity tests. Run from the project root:  python -m pytest -q"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from config import POWERBI, PROCESSED                      # noqa: E402
from incrementality import estimate, COVARIATES            # noqa: E402
from rfm import ORDER, segment                             # noqa: E402

read = lambda n: pd.read_csv(PROCESSED / f"{n}.csv")


def test_every_household_has_one_known_segment():
    h = read("rfm_households")
    assert h.household_id.is_unique and set(h.segment) <= set(ORDER)


def test_segment_rules():
    r = pd.Series([5, 3, 4, 1, 2, 1, 5])
    fm = pd.Series([5, 3, 1, 4, 1, 1, 5])
    new = pd.Series([False] * 6 + [True])
    assert list(segment(r, fm, new)) == ["Champions", "Loyal Customers", "Potential Loyalists", "At Risk", "Hibernating",
                                         "Lost Customers", "New Customers"]


def test_power_bi_totals_match_sql():
    b, k = pd.read_csv(POWERBI / "fact_basket.csv"), read("sql_kpi_overview").iloc[0]
    assert abs(b.revenue.sum() - k.total_revenue) < 1 and len(b) == k.transactions


def test_power_bi_keys_match():
    hh = set(pd.read_csv(POWERBI / "dim_household.csv").household_id)
    for t in ("fact_basket", "fact_mailing", "fact_household_month"):
        assert set(pd.read_csv(POWERBI / f"{t}.csv").household_id) <= hh


def test_retention_starts_at_100_percent():
    c = read("cohort_retention")
    assert (c[c.months_since == 0].retention == 1).all() and c.retention.between(0, 1).all()


def test_groups_are_balanced_on_earlier_spending():
    m = read("incrementality_main").query("campaign == 'Pooled' and metric == 'balance_gap'")
    assert (m.estimate.abs() < 0.05).all()


def simulated(lift, n=6000, seed=1):
    """Fake households where better customers are mailed more often and the true lift is known."""
    rng = np.random.default_rng(seed)
    level = rng.gamma(2, 20, n)
    obs = lambda extra=0: np.maximum(level + extra + rng.normal(0, 5, n), 0)
    mailed = rng.random(n) < 1 / (1 + np.exp(-(level - 40) / 20))
    m = obs()
    f = pd.DataFrame({"mailed": mailed, "match_spend": m, "base_spend": obs(), "during_spend": obs(lift * mailed),
                      "base_trips": 1.0, "during_trips": 1.0, "log_spend": np.log1p(m), "sqrt_spend": np.sqrt(m),
                      "sqrt_spend_early": np.sqrt(obs()), "log_trips": np.log1p(level), "log_vouchers": rng.random(n)})
    assert set(COVARIATES) <= set(f)
    return f


def test_method_recovers_a_known_lift_and_a_zero_lift():
    assert abs(estimate(simulated(4))[2] - 4) < 0.6
    assert abs(estimate(simulated(0))[2]) < 0.6
