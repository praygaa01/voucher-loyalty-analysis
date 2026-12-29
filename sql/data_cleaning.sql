-- data_cleaning.sql : raw layer -> clean star schema.

-- 1. PRODUCTS. Fuel is flagged because its "quantity" is a volume, not an item count.
CREATE OR REPLACE TABLE dim_product AS
SELECT product_id, manufacturer_id,
       coalesce(department, 'UNKNOWN')       AS department,
       brand,
       coalesce(product_category, 'UNKNOWN') AS product_category,
       coalesce(product_type, 'UNKNOWN')     AS product_type,
       package_size,
       (coalesce(department, '') = 'FUEL' OR coalesce(product_type, '') LIKE 'GASOLINE%') AS is_fuel
FROM raw.products;

-- 2. TRANSACTION LINES
--    * Timestamps are stored in UTC. In US-Eastern time every retail week starts exactly at
--      Monday 00:00, which confirms the shift. Without it, evening trips land on the next day.
--    * Lines with zero quantity and zero sales and no discount carry no information: dropped
--      (5,834 lines, including 320 baskets made up only of such lines).
--    * Lines without a match in products (mostly coupon adjustment lines) are KEPT, because
--      they hold real coupon discounts.
CREATE OR REPLACE TABLE fact_line AS
SELECT t.household_id, t.store_id, t.basket_id, t.product_id, t.week,
       timezone('America/New_York', timezone('UTC', t.transaction_timestamp))               AS sold_at,
       CAST(timezone('America/New_York', timezone('UTC', t.transaction_timestamp)) AS DATE) AS sold_date,
       CASE WHEN coalesce(p.is_fuel, FALSE) THEN 0 ELSE t.quantity END AS items,
       t.sales_value, t.retail_disc, t.coupon_disc, t.coupon_match_disc,
       coalesce(p.is_fuel, FALSE) AS is_fuel
FROM raw.transactions t
LEFT JOIN dim_product p USING (product_id)
WHERE NOT (t.quantity = 0 AND t.sales_value = 0
           AND t.retail_disc = 0 AND t.coupon_disc = 0 AND t.coupon_match_disc = 0);

-- 3. CAMPAIGNS. Flag those whose validity window is only partly inside 2017.
CREATE OR REPLACE TABLE dim_campaign AS
SELECT campaign_id, campaign_type,
       CAST(start_date AS DATE) AS start_date, CAST(end_date AS DATE) AS end_date,
       date_diff('day', start_date, end_date) + 1 AS duration_days,
       (start_date >= DATE '2017-01-01' AND end_date <= DATE '2017-12-31') AS fully_observed
FROM raw.campaign_descriptions;

-- 4. COUPONS. 4,872 exact duplicate rows removed.
CREATE OR REPLACE TABLE bridge_coupon_product AS
SELECT DISTINCT coupon_upc, campaign_id, product_id FROM raw.coupons;

CREATE OR REPLACE TABLE fact_redemption AS
SELECT row_number() OVER (ORDER BY redemption_date, household_id, coupon_upc, campaign_id) AS redemption_id,
       household_id, coupon_upc, campaign_id, CAST(redemption_date AS DATE) AS redemption_date
FROM raw.coupon_redemptions;

-- 5. MAILINGS: one row per household per campaign received, with the outcome.
CREATE OR REPLACE TABLE fact_mailing AS
SELECT m.campaign_id, m.household_id,
       count(r.redemption_id)                      AS redemptions,
       CAST(count(r.redemption_id) > 0 AS INTEGER) AS redeemed
FROM raw.campaigns m
LEFT JOIN fact_redemption r USING (campaign_id, household_id)
GROUP BY ALL;

-- 6. BASKETS: one row per shopping trip.
--    revenue       = what the retailer receives (sales_value)
--    customer_paid = revenue minus the part reimbursed through coupons
--    voucher_basket = a coupon discount was applied at the till
--    in_campaign    = the household held an active mailed campaign that day
CREATE OR REPLACE TABLE fact_basket AS
WITH b AS (
    SELECT basket_id, household_id, any_value(store_id) AS store_id, min(sold_date) AS sold_date,
           sum(sales_value) AS revenue,
           coalesce(sum(sales_value) FILTER (WHERE NOT is_fuel), 0) AS revenue_ex_fuel,
           sum(items) AS items,
           count(DISTINCT product_id) AS distinct_products,
           sum(retail_disc) AS loyalty_discount,
           sum(coupon_disc) AS coupon_discount,
           sum(coupon_match_disc) AS coupon_match_discount
    FROM fact_line GROUP BY basket_id, household_id
)
SELECT b.*, revenue - coupon_discount AS customer_paid,
       CAST(coupon_discount > 0 AS INTEGER) AS voucher_basket,
       CAST(EXISTS (SELECT 1 FROM fact_mailing m JOIN dim_campaign c USING (campaign_id)
                    WHERE m.household_id = b.household_id
                      AND b.sold_date BETWEEN c.start_date AND c.end_date) AS INTEGER) AS in_campaign
FROM b;

-- 7. HOUSEHOLDS
CREATE OR REPLACE TABLE dim_household AS
WITH shop AS (
    SELECT household_id, min(sold_date) AS first_purchase, max(sold_date) AS last_purchase,
           count(*) AS trips, sum(revenue) AS revenue, sum(revenue_ex_fuel) AS revenue_ex_fuel,
           sum(voucher_basket) AS voucher_trips
    FROM fact_basket GROUP BY 1
), promo AS (
    SELECT household_id, count(*) AS campaigns_received, sum(redemptions) AS redemptions
    FROM fact_mailing GROUP BY 1
)
SELECT s.*, date_trunc('month', first_purchase)::DATE AS cohort_month,
       coalesce(p.campaigns_received, 0) AS campaigns_received,
       coalesce(p.redemptions, 0)::INTEGER AS redemptions,
       CASE WHEN p.household_id IS NULL THEN 'Not mailed'
            WHEN p.redemptions > 0      THEN 'Mailed, redeemed'
            ELSE 'Mailed, never redeemed' END AS promo_group,
       coalesce(d.age, 'Unknown') AS age, coalesce(d.income, 'Unknown') AS income,
       coalesce(d.household_size, 'Unknown') AS household_size,
       coalesce(d.home_ownership, 'Unknown') AS home_ownership,
       coalesce(d.marital_status, 'Unknown') AS marital_status
FROM shop s
LEFT JOIN promo p USING (household_id)
LEFT JOIN raw.demographics d USING (household_id);

-- 8. CALENDAR
CREATE OR REPLACE TABLE dim_date AS
SELECT CAST(d AS DATE) AS date, year(d) AS year, month(d) AS month_no,
       strftime(d, '%b') AS month_name, date_trunc('month', d)::DATE AS month_start,
       date_trunc('week', d)::DATE AS week_start, strftime(d, '%a') AS weekday, isodow(d) AS weekday_no
FROM generate_series(DATE '2017-01-01', DATE '2017-12-31', INTERVAL 1 DAY) g(d);
