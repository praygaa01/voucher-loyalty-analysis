"""Create the report charts in screenshots/ from the result tables in data/processed."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from config import BLUE, GREY, INK, MUTED, ORANGE, PROCESSED, SCREENSHOTS

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 10.5, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#D1D5DB", "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "text.color": INK, "axes.titlelocation": "left", "figure.facecolor": "white"})


def read(name):
    return pd.read_csv(PROCESSED / f"{name}.csv")


def finish(fig, name, title, subtitle):
    fig.tight_layout(rect=(0, 0, 1, 0.87))
    fig.text(0.012, 0.955, title, fontsize=14, fontweight="bold", va="center")
    fig.text(0.012, 0.900, subtitle, fontsize=10, color=MUTED, va="center")
    SCREENSHOTS.mkdir(exist_ok=True)
    fig.savefig(SCREENSHOTS / f"{name}.png", dpi=160)
    plt.close(fig)


def pooled():
    m = read("incrementality_main")
    return m[(m.control_group == "Unmailed, no other campaign") & (m.campaign == "Pooled")].set_index("metric")


def lift_ladder():
    p = pooled()
    rows = [("Mailed vs unmailed households,\nbefore the campaign even starts", p.loc["raw_gap_baseline"], GREY),
            ("Same comparison during the campaign,\nhouseholds matched on earlier spending", p.loc["level_gap_during"], GREY),
            ("Change since before the campaign,\nmatched households (estimated lift)", p.loc["lift_spend"], ORANGE)]
    fig, ax = plt.subplots(figsize=(10, 4.4))
    for i, (label, e, color) in enumerate(rows):
        ax.barh(i, e.estimate, height=.5, color=color)
        ax.plot([e.ci_low, e.ci_high], [i, i], color=INK, lw=1.4)
        ax.text(e.ci_high + .7, i, f"${e.estimate:,.2f}", va="center", fontweight="bold")
    ax.set_yticks(range(3), [r[0] for r in rows], color=INK)
    ax.invert_yaxis()
    ax.axvline(0, color=MUTED, lw=1)
    ax.set_xlim(-2, 43)
    ax.set_xlabel("Difference in spending, USD per household per week (line = 95% confidence interval)")
    finish(fig, "01_lift_ladder", "The apparent voucher effect nearly disappears with a fair comparison",
           "Three large mailings (campaigns 8, 13, 18), spending excluding fuel")


def event_study():
    e = read("event_study")
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.axvspan(-.5, 6.5, color=ORANGE, alpha=.09, lw=0)
    ax.axvline(-8.5, color="#D1D5DB", lw=1)
    ax.plot(e.week, e.mailed, color=BLUE, lw=2)
    ax.plot(e.week, e.not_mailed, color="#7B8494", lw=2)
    ax.text(6.7, e.mailed.iloc[-1], "Mailed", color=INK, va="center", fontweight="bold")
    ax.text(6.7, e.not_mailed.iloc[-1], "Not mailed", color=INK, va="center", fontweight="bold")
    ax.set_ylim(0, 45)
    ax.set_xlim(-16.5, 9.5)
    for x, t in ((-12.5, "Matching window"), (-4.5, "Baseline window"), (3, "Campaign running")):
        ax.text(x, 43, t, ha="center", color=MUTED)
    ax.set_xlabel("Weeks relative to campaign launch")
    ax.set_ylabel("USD per household per week")
    finish(fig, "02_event_study", "Mailed households were already spending more before launch",
           "The gap opens before the voucher arrives and barely changes once the campaign is running")


def segments():
    s = read("rfm_segment_summary")
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.6), sharey=True)
    y = range(len(s))
    for ax, col, title, fmt in ((axes[0], "households", "Households", "{:,.0f}"),
                                (axes[1], "revenue_share", "Share of revenue", "{:.0%}"),
                                (axes[2], "redeemer_share_of_mailed", "Redeemed, of those mailed", "{:.0%}")):
        ax.barh(y, s[col], color=BLUE, height=.6)
        for i, v in enumerate(s[col]):
            ax.text(v + s[col].max() * .02, i, fmt.format(v), va="center")
        ax.set_title(title, fontsize=11, color=INK)
        ax.set_xlim(0, s[col].max() * 1.18)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
    axes[0].set_yticks(list(y), s.segment, color=INK)
    axes[0].invert_yaxis()
    top = s.set_index("segment").revenue_share
    finish(fig, "03_rfm_segments",
           f"Champions are {s.households[0] / s.households.sum():.0%} of households and {top['Champions']:.0%} of revenue",
           "They also redeem the most. 'New Customers' has 23 households, only one of them mailed")


def cohort_heatmap():
    c = read("cohort_retention")
    c = c[c.cohort_size >= 40]
    c["label"] = pd.to_datetime(c.cohort_month).dt.strftime("%b %Y") + "  (n=" + c.cohort_size.astype(str) + ")"
    order = c.drop_duplicates("label").label
    t = c.pivot(index="label", columns="months_since", values="retention").reindex(order)
    fig, ax = plt.subplots(figsize=(11, 4.4))
    sns.heatmap(t, annot=True, fmt=".0%", cmap="Blues", vmin=.4, vmax=1, linewidths=2, linecolor="white",
                cbar=False, ax=ax, annot_kws={"fontsize": 9.5})
    ax.set_xlabel("Months since first observed purchase")
    ax.set_ylabel("")
    ax.tick_params(length=0)
    plt.setp(ax.get_yticklabels(), rotation=0, color=INK)
    finish(fig, "04_cohort_heatmap", "Established customers stay; later cohorts drop off after their first month",
           "Share of households buying in each month. January is mostly existing customers; cohorts under 40 households are left out")


def already_buying():
    r = read("sql_redemption_already_buying").set_index("coupon_scope")
    order = ["All coupons", "Specific coupon (up to 100 products)", "Broad coupon (over 100 products)"]
    r = r.reindex(order)
    fig, ax = plt.subplots(figsize=(10, 3.9))
    ax.barh(range(3), r.already_buying, color=BLUE, height=.55)
    ax.barh(range(3), 1 - r.already_buying - .004, left=r.already_buying + .004, color=ORANGE, height=.55)
    for i, v in enumerate(r.already_buying):
        ax.text(v / 2, i, f"{v:.0%}", ha="center", va="center", color="white", fontweight="bold")
        ax.text(v + (1 - v) / 2, i, f"{1 - v:.0%}", ha="center", va="center", color=INK, fontweight="bold")
    ax.set_yticks(range(3), [f"{o}\nn = {int(n):,}" for o, n in zip(order, r.redemptions)], color=INK)
    ax.invert_yaxis()
    ax.set_xticks([])
    ax.spines[["bottom", "left"]].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (BLUE, ORANGE)]
    ax.legend(handles, ["Already bought a covered product in the previous 12 weeks", "Had not bought one"],
              loc="upper center", bbox_to_anchor=(.45, -.02), ncol=2, frameon=False)
    finish(fig, "05_already_buying", f"{r.already_buying.iloc[0]:.0%} of redemptions went to households already buying the product",
           "Redemptions from 27 March 2017 that match a purchase of a covered product on the same day")


def tiers():
    t = read("incrementality_by_tier")
    fig, ax = plt.subplots(figsize=(10, 3.9))
    ax.axvline(0, color=MUTED, lw=1)
    for i, r in t.iterrows():
        ax.plot([r.ci_low, r.ci_high], [i, i], color=ORANGE, lw=2.5, solid_capstyle="round")
        ax.plot(r.lift_spend, i, "o", ms=9, color=ORANGE, mec="white", mew=1.5)
        ax.text(6.0, i, f"${r.lift_spend:+.2f} per week ({r.lift_pct:+.0%})".replace("$-", "-$").replace("$+", "+$"), va="center")
    ax.set_yticks(range(3), [f"{r.tier}\n({r.redemption_rate:.0%} redeemed)" for r in t.itertuples()], color=INK)
    ax.set_ylim(2.5, -.5)
    ax.set_xlim(-3.5, 9.5)
    ax.set_xlabel("Estimated lift, USD per household per week (line = 95% confidence interval)")
    finish(fig, "06_lift_by_tier", "No spending tier shows a clear lift",
           "Every interval includes zero. Tiers are set 9 to 16 weeks before launch")


def monthly():
    m = read("sql_monthly_trend")
    x = pd.to_datetime(m.month).dt.strftime("%b")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    axes[0].plot(x, m.revenue / 1000, color=BLUE, lw=2, marker="o", ms=5)
    axes[0].set_ylim(0, 480)
    axes[0].set_title("Revenue, thousand USD", fontsize=11)
    axes[1].plot(x, m.voucher_basket_share * 100, color=ORANGE, lw=2, marker="o", ms=5)
    axes[1].set_ylim(0, 10)
    axes[1].set_title("Transactions using a voucher, %", fontsize=11)
    finish(fig, "07_monthly_trend", "Revenue is steady through 2017 and peaks in December",
           "Vouchers are used in roughly 5% to 7% of transactions every month")


def main():
    for f in (lift_ladder, event_study, segments, cohort_heatmap, already_buying, tiers, monthly):
        f()
        print("  chart:", f.__name__)


if __name__ == "__main__":
    main()
