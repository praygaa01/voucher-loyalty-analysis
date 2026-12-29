# Data dictionary

## Raw tables (`data/raw`)

| Table | One row is | Rows | Key |
|---|---|---|---|
| transactions | one product line on a receipt | 1,469,307 | household_id + basket_id + product_id |
| products | one product | 92,331 | product_id |
| demographics | one household (801 of 2,469) | 801 | household_id |
| campaigns | one household receiving one campaign | 6,589 | campaign_id + household_id |
| campaign_descriptions | one campaign | 27 | campaign_id |
| coupons | one coupon covering one product in one campaign | 116,204 | coupon_upc + product_id + campaign_id (after removing duplicates) |
| coupon_redemptions | one voucher used | 2,102 | household_id + coupon_upc + campaign_id + redemption_date |
| promotions | one product displayed or advertised in one store and week | 20,940,529 | product_id + store_id + week |

`promotions` covers in-store displays and mailers, which are not sent to individual households. It is kept but not used in the voucher analysis.

### transactions

| Column | Meaning |
|---|---|
| household_id, store_id, basket_id, product_id | Identifiers. One basket is one shopping trip |
| quantity | Units bought. For fuel this is a volume |
| sales_value | Amount the retailer receives, USD |
| retail_disc | Loyalty-card discount |
| coupon_disc | Coupon discount |
| coupon_match_disc | Extra discount when the retailer matches a coupon |
| week | Retail week, 1 to 53 |
| transaction_timestamp | Time of purchase, stored in UTC |

### Other columns

| Column | Meaning |
|---|---|
| campaign_type | A: large mailing. B and C: smaller campaigns |
| start_date, end_date | Period in which the campaign's coupons are valid |
| coupon_upc | Coupon code. One coupon can cover many products |
| department, product_category, product_type | Product hierarchy, broad to narrow |
| brand | National or Private (store brand) |
| age, income, household_size, home_ownership, marital_status, household_comp, kids_count | Demographics, in bands |

## Relationships

```mermaid
erDiagram
    HOUSEHOLD ||--o{ BASKET : makes
    HOUSEHOLD ||--o{ MAILING : receives
    CAMPAIGN  ||--o{ MAILING : "is sent as"
    CAMPAIGN  ||--o{ COUPON_PRODUCT : contains
    MAILING   ||--o{ REDEMPTION : "leads to"
    BASKET    ||--|{ LINE : contains
    PRODUCT   ||--o{ LINE : "appears on"
    PRODUCT   ||--o{ COUPON_PRODUCT : "is covered by"
```

## Fields created in this project

| Field | Definition |
|---|---|
| revenue | Sum of sales_value |
| revenue_ex_fuel | Revenue without fuel. Used for the voucher effect |
| voucher_basket | 1 if any coupon discount was applied on the trip |
| in_campaign | 1 if the household held an active mailed campaign that day |
| redeemed | 1 if the household used at least one voucher from that campaign |
| promo_group | Not mailed / Mailed, never redeemed / Mailed, redeemed |
| cohort_month | Month of first observed purchase |
| segment | RFM segment, rules in notebook 4 |
