"""Do mailed voucher campaigns generate EXTRA spending?

Vouchers were not sent at random: better customers were mailed more. The design:

  weeks -16..-9   MATCHING window   households are weighted so that mailed and unmailed
                                    groups have the same earlier spending, trips and voucher use
  weeks  -8..-1   BASELINE window   not used for weighting, so it works as a placebo test:
                                    any gap that shows up here cannot be caused by the campaign
  campaign weeks  CAMPAIGN window   effect = change from baseline, mailed minus unmailed

Weighting = propensity-score "overlap weights": households that could plausibly have been in
either group count most. Uncertainty = bootstrap over households (the same household can be
in all three campaigns). Spending excludes fuel. The unmailed group excludes anyone who held
ANY other campaign during the 16 weeks or the campaign itself.
"""
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from build_database import connect
from config import MAIN_CAMPAIGNS, PROCESSED, SEED

WEEK = pd.Timedelta(days=7)
PRE_WEEKS, BASE_WEEKS = 16, 8
COVARIATES = ["match_spend", "log_spend", "sqrt_spend", "sqrt_spend_early", "log_trips", "log_vouchers"]


def overlap_weights(x, treated):
    """Weight = probability of being in the OTHER group (Li, Morgan & Zaslavsky, 2018)."""
    x = StandardScaler().fit_transform(x)
    p = LogisticRegression(C=1e3, max_iter=2000).fit(x, treated).predict_proba(x)[:, 1]
    return np.where(treated, 1 - p, p)


def load():
    con = connect()
    d = dict(
        trips=con.execute("SELECT household_id, sold_date, revenue_ex_fuel AS spend, voucher_basket FROM fact_basket").df(),
        mail=con.execute("SELECT * FROM fact_mailing").df(),
        camp=con.execute("SELECT * FROM dim_campaign ORDER BY 1").df().set_index("campaign_id"))
    con.close()
    d["trips"]["sold_date"] = pd.to_datetime(d["trips"].sold_date)
    for c in ("start_date", "end_date"):
        d["camp"][c] = pd.to_datetime(d["camp"][c])
    d["hh"] = np.sort(d["trips"].household_id.unique())
    return d


def window(d, start, end):
    t = d["trips"]
    t = t[(t.sold_date >= start) & (t.sold_date < end)]
    g = t.groupby("household_id").agg(spend=("spend", "sum"), trips=("spend", "size"), vouchers=("voucher_basket", "sum"))
    return g.reindex(d["hh"]).fillna(0)


def campaign_frame(d, cid, clean_controls=True):
    camp, mail, hh = d["camp"], d["mail"], d["hh"]
    start, end = camp.start_date[cid], camp.end_date[cid] + pd.Timedelta(days=1)
    weeks = (end - start) / WEEK
    match, early = window(d, start - 16 * WEEK, start - 8 * WEEK), window(d, start - 16 * WEEK, start - 12 * WEEK)
    base, during = window(d, start - 8 * WEEK, start), window(d, start, end)
    others = [k for k in camp.index if k != cid and camp.start_date[k] < end and camp.end_date[k] >= start - 16 * WEEK]
    f = pd.DataFrame({
        "household_id": hh, "campaign_id": cid,
        "mailed": np.isin(hh, mail[mail.campaign_id == cid].household_id),
        "redeemed": np.isin(hh, mail[(mail.campaign_id == cid) & (mail.redeemed == 1)].household_id),
        "other_campaign": np.isin(hh, mail[mail.campaign_id.isin(others)].household_id),
        "log_spend": np.log1p(match.spend).values, "sqrt_spend": np.sqrt(match.spend).values,
        "sqrt_spend_early": np.sqrt(early.spend).values, "log_trips": np.log1p(match.trips).values,
        "log_vouchers": np.log1p(match.vouchers).values,
        "match_spend": match.spend.values / 8, "base_spend": base.spend.values / 8,
        "during_spend": during.spend.values / weeks,
        "match_trips": match.trips.values / 8, "base_trips": base.trips.values / 8,
        "during_trips": during.trips.values / weeks})
    keep = (f.match_trips > 0) & (f.mailed | (~f.other_campaign if clean_controls else True))
    return f[keep].reset_index(drop=True)


METRICS = ["balance_gap", "placebo_gap", "lift_spend", "lift_trips", "baseline_spend", "baseline_trips",
           "raw_gap_baseline", "level_gap_during", "raw_did"]


def estimate(f):
    t = f.mailed.to_numpy()
    w = overlap_weights(f[COVARIATES].to_numpy(), t)

    def gap(y):
        y = y.to_numpy()
        return np.average(y[t], weights=w[t]) - np.average(y[~t], weights=w[~t])

    change = f.during_spend - f.base_spend
    return np.array([
        gap(f.match_spend), gap(f.base_spend - f.match_spend), gap(change), gap(f.during_trips - f.base_trips),
        np.average(f.base_spend[t], weights=w[t]), np.average(f.base_trips[t], weights=w[t]),
        f.base_spend[t].mean() - f.base_spend[~t].mean(), gap(f.during_spend),
        change[t].mean() - change[~t].mean()])


def bootstrap(frames, hh, fn, n_boot, seed=SEED):
    """Resample households; the same draw is applied to every campaign."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_boot):
        draws = pd.Series(np.bincount(rng.integers(0, len(hh), len(hh)), minlength=len(hh)), index=hh)
        out.append([fn(f.loc[np.repeat(f.index.values, draws.reindex(f.household_id).values)]) for f in frames])
    return np.array(out)


def summary_rows(frames, boot, point, label):
    rows = []
    for i, name in enumerate(["Pooled"] + [str(f.campaign_id.iloc[0]) for f in frames]):
        b = boot.mean(axis=1) if i == 0 else boot[:, i - 1]
        p = point.mean(axis=0) if i == 0 else point[i - 1]
        for j, m in enumerate(METRICS):
            lo, hi = np.percentile(b[:, j], [2.5, 97.5])
            rows.append((label, name, m, p[j], lo, hi, b[:, j].std()))
    return pd.DataFrame(rows, columns=["control_group", "campaign", "metric", "estimate", "ci_low", "ci_high", "se"])


def main_effects(d, n_boot=1000):
    parts = []
    for label, clean in (("Unmailed, no other campaign", True), ("All unmailed", False)):
        frames = [campaign_frame(d, c, clean) for c in MAIN_CAMPAIGNS]
        point = np.array([estimate(f) for f in frames])
        parts.append(summary_rows(frames, bootstrap(frames, d["hh"], estimate, n_boot), point, label))
    return pd.concat(parts, ignore_index=True)


def by_customer_value(d, n_boot=1000):
    """Lift by spending tier, with tiers set in the matching window (before any campaign effect)."""
    rows = []
    frames = [campaign_frame(d, c) for c in MAIN_CAMPAIGNS]
    for f in frames:
        f["tier"] = pd.qcut(f.match_spend.rank(method="first"), 3, labels=["Low spenders", "Mid spenders", "High spenders"])
    for tier in ("Low spenders", "Mid spenders", "High spenders"):
        sub = [f[f.tier == tier].reset_index(drop=True) for f in frames]
        point = np.array([estimate(f) for f in sub]).mean(axis=0)
        boot = bootstrap(sub, d["hh"], estimate, n_boot).mean(axis=1)
        lo, hi = np.percentile(boot[:, 2], [2.5, 97.5])
        plo, phi = np.percentile(boot[:, 1], [2.5, 97.5])
        mailed = pd.concat([f[f.mailed] for f in sub])
        rows.append((tier, len(mailed), mailed.redeemed.mean(), point[4], point[2], lo, hi, point[2] / point[4], point[1], plo, phi))
    return pd.DataFrame(rows, columns=["tier", "mailings", "redemption_rate", "baseline_spend", "lift_spend", "ci_low",
                                       "ci_high", "lift_pct", "placebo_gap", "placebo_low", "placebo_high"])


def redeemer_comparison(d):
    """Mailed households only: change in weekly spend, redeemers vs non-redeemers.
    Redeemers CHOSE to redeem, so this is an association and not an effect."""
    m = pd.concat([campaign_frame(d, c) for c in MAIN_CAMPAIGNS]).query("mailed").copy()
    m["change"] = m.during_spend - m.base_spend
    per_hh = m.groupby(["household_id", "redeemed"]).change.mean().reset_index()
    a, b = per_hh[per_hh.redeemed].change, per_hh[~per_hh.redeemed].change
    test = stats.ttest_ind(a, b, equal_var=False)
    ci = test.confidence_interval()
    g = m.groupby("redeemed").agg(mailings=("change", "size"), baseline=("base_spend", "mean"), during=("during_spend", "mean"),
                                  change=("change", "mean")).reset_index()
    g["difference_in_change"], g["ci_low"], g["ci_high"], g["p_value"] = a.mean() - b.mean(), ci.low, ci.high, test.pvalue
    return g


def event_study(d):
    """Weighted weekly spend, mailed vs unmailed, from 16 weeks before to 7 weeks after launch."""
    parts = []
    for c in MAIN_CAMPAIGNS:
        f = campaign_frame(d, c)
        t, w = f.mailed.to_numpy(), overlap_weights(f[COVARIATES].to_numpy(), f.mailed.to_numpy())
        start = d["camp"].start_date[c]
        for k in range(-PRE_WEEKS, 7):
            y = window(d, start + k * WEEK, start + (k + 1) * WEEK).spend.reindex(f.household_id).to_numpy()
            parts.append((c, k, np.average(y[t], weights=w[t]), np.average(y[~t], weights=w[~t])))
    e = pd.DataFrame(parts, columns=["campaign_id", "week", "mailed", "not_mailed"])
    e = e.groupby("week")[["mailed", "not_mailed"]].mean().reset_index()
    e["gap"] = e.mailed - e.not_mailed
    e["window"] = np.select([e.week < -8, e.week < 0], ["Matching", "Baseline"], "Campaign")
    return e


def test_design(d):
    """Households needed PER GROUP in a randomised holdout test (80% power, 5% significance)."""
    change = pd.concat([f[f.mailed] for f in (campaign_frame(d, c) for c in MAIN_CAMPAIGNS)])
    sd, mean = (change.during_spend - change.base_spend).std(), change.base_spend.mean()
    z = stats.norm.ppf(0.975) + stats.norm.ppf(0.80)
    return pd.DataFrame([(pct, pct * mean, sd, int(np.ceil(2 * (z * sd / (pct * mean)) ** 2)))
                         for pct in (0.02, 0.03, 0.05, 0.10)],
                        columns=["detectable_lift_pct", "detectable_lift_usd_week", "sd_of_change", "households_per_group"])


def main(n_boot=1000):
    d = load()
    out = {"incrementality_main": main_effects(d, n_boot), "incrementality_by_tier": by_customer_value(d, n_boot),
           "redeemer_vs_nonredeemer": redeemer_comparison(d), "event_study": event_study(d),
           "test_design": test_design(d)}
    for name, df in out.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
    pooled = out["incrementality_main"].query("campaign == 'Pooled'")
    print(pooled.round(3).to_string(index=False))
    for k in ("incrementality_by_tier", "redeemer_vs_nonredeemer", "event_study", "test_design"):
        print(f"\n{k}\n{out[k].round(3).to_string(index=False)}")


if __name__ == "__main__":
    main()
