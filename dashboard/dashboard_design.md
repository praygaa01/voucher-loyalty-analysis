# Dashboard guide

There are two versions of the same report:

- `voucher_loyalty_dashboard.pbix`: one file with the data inside. Use this to view and share.
- `voucher_loyalty_dashboard.pbip`: a **Power BI Project**, stored as text files so Git can track changes.

## Refresh the data

1. Open the `.pbix`. A Microsoft sign-in window may appear; you can close it.
2. If your project is not in `D:\Portofolio\voucher-loyalty-analysis`: **Home > Transform data > Edit parameters**, change `DataFolder`, and keep the final backslash.
3. Click **Home > Refresh**. If a yellow bar says "pending changes", click **Apply changes**.
4. Save.

The `.pbip` opens empty the first time on a new computer. Click **Refresh now** in the yellow bar.

## Data model

*Star schema*: tabel fakta (kejadian) di tengah, tabel dimensi (keterangan) di sekelilingnya.

| From (many) | To (one) | Why |
|---|---|---|
| FactBasket.household_id | DimHousehold.household_id | Filter trips by segment |
| FactBasket.date | DimDate.date | Filter trips by month |
| FactMailing.household_id | DimHousehold.household_id | Redemption by segment |
| FactMailing.campaign_id | DimCampaign.campaign_id | Redemption by campaign |
| FactHouseholdMonth.household_id | DimHousehold.household_id | Retention by segment |
| FactHouseholdMonth.month | DimDate.date | Retention by month |

*One-to-many* means one household has many trips. A filter flows from the "one" side to the "many" side: choose *Champions* in a slicer and every trip total follows.

Tables starting with `Res` hold results calculated in Python (matching and bootstrap are not practical in DAX). They have no relationships, so **slicers do not change them**.

## Pages

| Page | Question | Main visuals |
|---|---|---|
| 1 Executive Overview | How is the business doing? | KPI cards, monthly revenue and trips, voucher vs no voucher |
| 2 Customer Intelligence | Who creates the value? | Households, revenue, spend and frequency by segment |
| 3 Retention & Loyalty | Do customers return? | Cohort heatmap, monthly retention, repeat rate |
| 4 Promotional Effectiveness | Is the spending incremental? | Lift comparison, weekly spend around launch, campaign table |

## Design rules

- Blue `#2563A8`: main measure and mailed households. Orange `#E08A1E`: vouchers and lift. Grey: comparison.
- The page header states the takeaway, not only the topic.
- Charts start at zero, and one chart has one axis.

## Practise changing it

1. Click a chart. The **Visualizations** pane shows which field is in which slot.
2. Drag `DimHousehold[income]` onto the segment axis to see the same measure by income.
3. Open **Model view** (left side) to see the relationships as lines.
4. Click a measure under `_Measures` to read its formula. [dax_measures.md](dax_measures.md) explains each one.
