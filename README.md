# Do Vouchers Actually Drive Customer Purchases?

**Analyzing promotional effectiveness and customer loyalty: an end-to-end data analytics project using SQL, Python and Power BI**

> Trips with a voucher are worth **2.5 times** as much as trips without one. That looks like success. A fairer comparison finds **no clear evidence of extra spending**: an estimated +$0.69 per household per week, with a 95% interval from -$0.59 to +$1.98.

![The apparent voucher effect nearly disappears](screenshots/01_lift_ladder.png)

## Business problem

A grocery retailer mails vouchers to its customers. Do the vouchers generate additional purchases, or do they discount purchases that would have happened anyway? Those two cases look identical in a normal sales report, but only one is worth paying for.

## Objectives

1. Measure whether mailed voucher campaigns create incremental spending.
2. Segment customers by value and loyalty (RFM).
3. Measure retention and its relationship with promotions.
4. Turn the findings into recommendations a marketing team can act on.

## Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | Vouchers go to customers who are already better | Mailed households spent $34.81 a week more than unmailed ones *before* the campaigns began |
| 2 | No clear lift in spending | +$0.69 per household per week (about 2%), 95% interval -$0.59 to +$1.98 |
| 3 | No change in shopping frequency | +0.003 trips per week, 95% interval -0.04 to +0.05 |
| 4 | Most redemptions reward existing buyers | 62% of redemptions went to households that had bought a covered product in the previous 12 weeks |
| 5 | Value is concentrated | Champions are 23% of households and 50% of revenue |
| 6 | Vouchers are the small lever | Loyalty-card price cuts cost $792K; coupon discounts total $26K |
| 7 | Early weeks matter most | Established households hold close to 90% monthly retention; households first seen in February to May drop to about 60-75% after one month |

![Mailed households were already spending more](screenshots/02_event_study.png)

## Business recommendations

1. **Run a randomised holdout test before increasing the voucher budget.** About 1,700 households per group would detect a 5% lift. Without a holdout, the effect cannot be proven either way.
2. **Aim vouchers at products the household does not buy yet.** Broad coupons went to existing buyers 91% of the time; specific ones 49%.
3. **Stop reporting "voucher basket value" as campaign success.** Report lift against a control group instead.
4. **Make At Risk households the first test group.** They are 14% of revenue and spend like Loyal Customers, but have shopped less recently.
5. **Review loyalty-card price cuts first when looking for savings.** They are about 30 times larger than coupon discounts, and half go to Champions.

Details and confidence levels: [analytical findings](reports/analytical_findings.md). Two-minute version: [executive summary](reports/executive_summary.md).

## Dashboard

Four interactive pages in Power BI, built on a star schema with 23 documented DAX measures.

**1. Executive Overview**
![Executive Overview](screenshots/dashboard_1_executive_overview.png)

**2. Customer Intelligence**
![Customer Intelligence](screenshots/dashboard_2_customer_intelligence.png)

**3. Retention & Loyalty**
![Retention and Loyalty](screenshots/dashboard_3_retention_loyalty.png)

**4. Promotional Effectiveness**
![Promotional Effectiveness](screenshots/dashboard_4_promotional_effectiveness.png)

Open `dashboard/voucher_loyalty_dashboard.pbix` in Power BI Desktop. The same report is stored as text in the `.pbip` project, so changes can be reviewed in Git. More: [dashboard guide](dashboard/dashboard_design.md), [DAX measures explained](dashboard/dax_measures.md).

## Dataset

**The Complete Journey** (dunnhumby / 84.51°): household-level grocery transactions with campaign and coupon history.

This project uses the **one-year edition** (2017; 2,469 households; 1.47 million receipt lines; 27 campaigns), distributed through the [`completejourney`](https://cran.r-project.org/package=completejourney) R package and its [Python version](https://pypi.org/project/completejourney-py/). The two-year original is available from [dunnhumby Source Files](https://www.dunnhumby.com/source-files/) after filling in a form. The Python package describes the data as simulated from real shopping patterns, so the findings demonstrate a method and should not be read as facts about a specific retailer.

Table and column descriptions: [data dictionary](docs/data_dictionary.md).

## Tools

| Tool | Used for |
|---|---|
| **SQL (DuckDB)** | Cleaning, star schema, business queries |
| **Python** (pandas, scikit-learn, SciPy, Matplotlib, seaborn) | RFM, cohorts, matching, difference-in-differences, bootstrap |
| **Power BI** | Interactive four-page dashboard with DAX measures |
| **Git** | Version control; the dashboard is stored as text files (PBIP), so changes are reviewable |

DuckDB was chosen over PostgreSQL because it needs no server, reads Parquet directly, and handles 21 million rows on a laptop.

## Data cleaning

- Converted timestamps from UTC to US Eastern. The proof: retail weeks then start exactly on Monday at 00:00.
- Removed 5,834 empty receipt lines. Total revenue is unchanged.
- Excluded fuel volume from item counts, and fuel from the voucher-effect analysis.
- Kept lines without a product match, because they carry real coupon discounts.
- Removed 4,872 duplicate coupon rows.
- Nine automatic checks stop the pipeline if the data is inconsistent.

## Method

1. **Matching.** Mailed and unmailed households are weighted to have the same spending, trips and voucher use 9 to 16 weeks before launch.
2. **Placebo test.** The 8 weeks before launch were not used for matching. The groups already differed by $6.80 a week there, so matching alone would have reported a false effect.
3. **Difference-in-differences.** The lift is the change from those 8 weeks to the campaign weeks, mailed minus unmailed.
4. **Uncertainty.** 95% intervals from 1,000 bootstrap samples of households.
5. **Method check.** An automated test confirms the method recovers a known lift from simulated data.

## Limitations

- **Vouchers were not randomly assigned.** The method reduces selection bias but cannot remove it. These are estimates, not proof.
- **A small lift is still possible.** The interval allows up to about +6%.
- If the retailer chose households *because* of a temporary spending peak before launch, the true lift would be understated.
- **No profit analysis.** Product cost is not in the data, so margin is not reported.
- The main estimate covers the three largest mailings (campaigns 8, 13 and 18), not every campaign.
- The panel contains frequent shoppers only, and one year is too short to separate seasonality or lifetime value.

## Reproduce it

Requires Python 3.10 or newer.

```powershell
git clone https://github.com/praygaa01/voucher-loyalty-analysis.git
cd voucher-loyalty-analysis
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src/run_all.py
python -m pytest -q
```

`run_all.py` downloads the data (about 32 MB), rebuilds every table and chart, and takes 2 to 3 minutes. Then open the dashboard in Power BI Desktop and press Refresh. If your folder is different, change the `DataFolder` parameter first ([guide](dashboard/dashboard_design.md)).

## Project structure

```
data/raw/            original files (downloaded, not in Git)
data/processed/      result tables; powerbi/ holds the dashboard tables
sql/                 schema, cleaning, business queries
src/                 pipeline scripts; run_all.py runs everything
notebooks/           five annotated notebooks, in reading order
dashboard/           Power BI project, DAX documentation, build guide
reports/             executive summary and full findings
screenshots/         charts and dashboard pages
docs/                data dictionary and visualization guide
tests/               automated tests
```
