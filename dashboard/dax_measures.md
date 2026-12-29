# DAX measures

Every measure lives in the `_Measures` table, grouped in display folders. This file is generated from `src/build_powerbi.py`.

**Measure vs column.** A column stores a value for every row. A *measure* is a formula that Power BI recalculates for whatever is selected (satu rumus, hasilnya mengikuti filter yang sedang aktif). That is why one `Total Revenue` measure works on every page.

**`CALCULATE`** runs a measure again with a changed filter. **`DIVIDE`** divides safely when the denominator is zero.

## Sales

### Total Revenue

```dax
Total Revenue = SUM ( FactBasket[revenue] )
```

Adds up what the retailer received for all baskets in the current filter.

### Transactions

```dax
Transactions = COUNTROWS ( FactBasket )
```

One row per shopping trip, so counting rows counts trips.

### Customers

```dax
Customers = DISTINCTCOUNT ( FactBasket[household_id] )
```

Each household is counted once, however often it shops.

### Avg Transaction Value

```dax
Avg Transaction Value = DIVIDE ( [Total Revenue], [Transactions] )
```

Revenue per trip. DIVIDE returns blank instead of an error when there are no trips.

### Avg Items per Basket

```dax
Avg Items per Basket = AVERAGE ( FactBasket[items] )
```

Average item count per trip. Fuel volume is excluded.

## Customers

### Revenue per Customer

```dax
Revenue per Customer = DIVIDE ( [Total Revenue], [Customers] )
```

Observed spending per household in the period. This is not a forecast of lifetime value.

### Trips per Customer

```dax
Trips per Customer = DIVIDE ( [Transactions], [Customers] )
```

Purchase frequency.

### Revenue Share

```dax
Revenue Share = DIVIDE ( [Total Revenue], CALCULATE ( [Total Revenue], ALL ( DimHousehold ) ) )
```

This segment's revenue divided by revenue of all households. ALL removes the household filter for the denominator.

## Retention

### Monthly Retention Rate

```dax
Monthly Retention Rate = AVERAGE ( FactHouseholdMonth[retained_next_month] )
```

Of the households active in a month, the share that also bought in the next month. December is blank because January 2018 is not in the data.

### Repeat Purchase Rate

```dax
Repeat Purchase Rate = AVERAGE ( FactHouseholdMonth[repeat_buyer] )
```

Share of active households with two or more trips in the month.

### Cohort Retention

```dax
Cohort Retention = DIVIDE ( SUM ( ResCohort[active] ), SUM ( ResCohort[cohort_size] ) )
```

Households still buying N months after their first purchase, divided by the cohort's starting size.

### Adjusted Retention

```dax
Adjusted Retention = AVERAGE ( ResPromoRetention[retention] )
```

Retention after weighting mailed and unmailed households to look alike. Calculated in Python.

## Vouchers

### Mailings

```dax
Mailings = COUNTROWS ( FactMailing )
```

One row per household per campaign received.

### Voucher Redemption Rate

```dax
Voucher Redemption Rate = DIVIDE ( SUM ( FactMailing[redeemed] ), [Mailings] )
```

Share of mailings where the household used at least one voucher. It follows segment and campaign filters but not the month filter, because a mailing has no single month.

### Redemptions

```dax
Redemptions = SUM ( FactMailing[redemptions] )
```

Number of campaign vouchers used.

### Voucher Transaction Share

```dax
Voucher Transaction Share = DIVIDE ( CALCULATE ( [Transactions], FactBasket[basket_type] = "Voucher used" ), [Transactions] )
```

CALCULATE recounts the trips, keeping only those with a voucher.

### Coupon Discount

```dax
Coupon Discount = SUM ( FactBasket[coupon_discount] )
```

Total value of coupon discounts.

### Loyalty Card Discount

```dax
Loyalty Card Discount = SUM ( FactBasket[loyalty_discount] )
```

Total value of loyalty-card price cuts.

## Incrementality

### Spending Difference

```dax
Spending Difference = SUM ( ResLift[usd_per_week] )
```

USD per household per week. Read one comparison at a time: the rows must not be added together.

### CI Low

```dax
CI Low = SUM ( ResLift[ci_low] )
```

Lower end of the 95% confidence interval.

### CI High

```dax
CI High = SUM ( ResLift[ci_high] )
```

Upper end of the 95% confidence interval.

### Weekly Spend

```dax
Weekly Spend = AVERAGE ( ResEventStudy[spend] )
```

Weighted weekly spending around campaign launch.

### Share of Redemptions

```dax
Share of Redemptions = SUM ( ResAlreadyBuying[redemption_share] )
```

Split of redemptions between existing and new buyers of the product.
