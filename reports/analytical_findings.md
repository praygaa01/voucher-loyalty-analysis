# Analytical findings

Data: 2,469 households, 155,528 shopping trips, $4.60M revenue, 27 campaigns, calendar year 2017. All amounts are USD.

## A. Promotional effectiveness

**Reach.** 1,559 households (63%) received at least one campaign and 410 redeemed at least one voucher. Of 6,589 household-campaign mailings, 12.0% led to a redemption: Type A 16.6%, Type B 6.5%, Type C 5.9%. In total 2,102 vouchers were redeemed.

**Raw comparison (not an effect).**

| | Voucher used | No voucher |
|---|---|---|
| Transactions | 9,827 (6.3%) | 145,701 |
| Average basket | $68.44 | $26.93 |
| Average items | 31.0 | 11.0 |

Inside the same household the gap is still $32. That does not settle the question: people use vouchers on their big shops.

**Incrementality.** Campaigns 8, 13 and 18 were mailed to more than 1,000 households each. Spending excludes fuel; the comparison group held no other campaign.

| Step | Mailed minus unmailed, per household per week | 95% interval |
|---|---|---|
| All households, 8 weeks before launch | $34.81 | $32.53 to $37.09 |
| Matched, 8 weeks before launch (**placebo**) | $6.80 | $5.26 to $8.33 |
| Matched, during the campaign | $7.48 | $5.85 to $9.22 |
| **Change (estimated lift)** | **$0.69** | **-$0.59 to $1.98** |
| Change in weekly trips | 0.003 | -0.04 to 0.05 |

The placebo row matters most. Matching on earlier spending still left a $6.80 gap *before* the campaign existed. A study that stopped at matching would have announced a $7.48 "voucher effect".

**Robustness.** Using all unmailed households as the comparison group gives $1.05 (-$0.23 to $2.33). Each campaign alone also has an interval that includes zero. A plain before-and-after comparison without matching gives $0.10 (-$0.93 to $1.09).

**By spending tier.** Low: -$0.15 (-$1.85 to $1.70). Mid: +$1.25 (-$0.46 to $2.97). High: +$1.55 (-$2.28 to $5.38). None is clearly different from zero, and the ranges overlap, so the data does not show that one tier responds better.

**Redeemers.** Redeemers raised weekly spending by $7.29 more than mailed households that did not redeem ($4.42 to $10.16, p < 0.001). They *chose* to redeem, so this is an association, not an effect.

**Would they have bought it anyway?** For 1,770 redemptions with 12 weeks of history:

| Coupon | Already buying a covered product |
|---|---|
| All | 62% |
| Specific (up to 100 products) | 49% |
| Broad (over 100 products) | 91% |

Of the redeemers who were new to the product and could be followed for 12 weeks (359 redemptions), 25% bought it again.

## B. Customer segments (RFM)

| Segment | Households | Revenue share | Avg spend | Avg trips | Redeemed, of those mailed |
|---|---|---|---|---|---|
| Champions | 570 | 49.8% | $4,015 | 136 | 41% |
| Loyal Customers | 539 | 25.4% | $2,167 | 71 | 25% |
| Potential Loyalists | 364 | 4.5% | $568 | 24 | 9% |
| New Customers | 23 | 0.1% | $101 | 4 | (1 mailed) |
| At Risk | 282 | 13.7% | $2,240 | 69 | 20% |
| Hibernating | 276 | 3.2% | $539 | 21 | 5% |
| Lost Customers | 415 | 3.3% | $361 | 13 | 4% |

Rules are in notebook 4. Segments are relative to this panel of frequent shoppers. They use the full year, so they describe customers and do not show that vouchers changed them.

## C. Retention

- 89% to 92% of households active in one month buy again in the next.
- About 83% of active households make two or more trips in a month.
- The January group (1,983 households) is mostly existing customers and stays near 88% to 90%.
- Cohorts from February to May (46 to 185 households) fall to 59% to 74% after one month. The first month is when customers most often stop.
- **Promotions and retention.** Among households active in January, 98.4% of those mailed between February and June bought in the fourth quarter, against 93.7% of the rest. After adjustment the gap is 2.0 points (0.4 to 3.6). This is an association: the placebo test above shows that adjustment does not fully remove the difference between the groups.

## D. Spending and discounts

- Loyalty-card discounts total $791,651, coupon discounts $26,360 and retailer coupon matching $4,543.
- Champions receive 49% of loyalty-card discounts and 58% of coupon discounts, close to or above their 50% revenue share.
- The top 10% of households bring 35% of revenue.
- **Gross margin is not available.** There is no product cost, so revenue is never presented as profit. The data also does not say who finally pays for each coupon.

## E. Recommendations

| Question | Answer | Confidence |
|---|---|---|
| Should the voucher budget grow? | Not before a randomised holdout test. About 1,700 households per group detects a 5% lift; 4,700 are needed for 3%. | High |
| Which vouchers look inefficient? | Broad ones: 91% go to existing buyers. | High that it rewards existing buyers; medium that it is wasted |
| Should loyal customers get fewer vouchers? | Test it. High spenders redeem most, but show no clear lift. | Medium |
| Should inactive customers get vouchers? | Unproven. Low spenders redeem 4% of mailings with no visible lift. Do not scale without a test. | Low |
| Who should be tested first? | At Risk households: 282 households, $632K revenue. That is too few to test alone, so pool several mailings. | Medium |
| How can retention improve without hurting margin? | Focus on the first month of new customers, and review loyalty-card price cuts, the largest discount cost. | Medium |

## Method notes

- **Overlap weights.** A logistic model estimates the chance of being mailed from earlier spending, trips and voucher use. Each household is weighted by its chance of being in the *other* group (Li, Morgan and Zaslavsky, 2018).
- **Why two pre-campaign windows?** If matching and baseline use the same weeks, unmailed households picked for one lucky high week fall back later, and the campaign appears to work. An early prototype showed this error: about +$5 a week of false lift.
- **Bootstrap.** Households are resampled 1,000 times, keeping each household's campaigns together.
- **Remaining risk.** If mailing decisions reacted to spending in the last 8 weeks, the estimate could be too low. The gap is stable across those weeks, which is reassuring but not proof.
