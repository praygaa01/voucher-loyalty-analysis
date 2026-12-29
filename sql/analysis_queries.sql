-- analysis_queries.sql : business questions answered directly in SQL.
-- Each query starts with "-- name:" so src/run_sql_analysis.py can run and save it
-- to data/processed/sql_<name>.csv.

-- name: kpi_overview
-- Headline KPIs. Redemption rate = mailed household-campaign pairs with at least one redemption.
SELECT sum(revenue) AS total_revenue, count(*) AS transactions,
       count(DISTINCT household_id) AS customers, avg(revenue) AS avg_transaction_value,
       avg(voucher_basket) AS voucher_basket_share,
       sum(coupon_discount) AS coupon_discount, sum(coupon_match_discount) AS coupon_match_discount,
       sum(loyalty_discount) AS loyalty_discount,
       (SELECT avg(redeemed) FROM fact_mailing) AS redemption_rate,
       (SELECT count(*) FROM fact_redemption) AS redemptions
FROM fact_basket;

-- name: monthly_trend
SELECT date_trunc('month', sold_date)::DATE AS month, sum(revenue) AS revenue, count(*) AS transactions,
       count(DISTINCT household_id) AS active_customers, avg(revenue) AS avg_basket,
       avg(voucher_basket) AS voucher_basket_share
FROM fact_basket GROUP BY 1 ORDER BY 1;

-- name: voucher_vs_regular_basket
-- Raw comparison. Vouchers are used on big shopping trips, so this is NOT their effect.
SELECT CASE voucher_basket WHEN 1 THEN 'Voucher used' ELSE 'No voucher' END AS basket_type,
       count(*) AS transactions, avg(revenue) AS avg_basket, median(revenue) AS median_basket,
       avg(items) AS avg_items, sum(revenue) AS revenue
FROM fact_basket GROUP BY 1 ORDER BY 1;

-- name: voucher_vs_regular_same_household
-- Same comparison inside each household: removes "who uses vouchers" but not "which trip".
WITH h AS (
    SELECT household_id,
           avg(revenue) FILTER (WHERE voucher_basket = 1) AS with_voucher,
           avg(revenue) FILTER (WHERE voucher_basket = 0) AS without_voucher
    FROM fact_basket GROUP BY 1)
SELECT count(*) AS households, avg(with_voucher) AS with_voucher, avg(without_voucher) AS without_voucher,
       avg(with_voucher - without_voucher) AS avg_difference
FROM h WHERE with_voucher IS NOT NULL AND without_voucher IS NOT NULL;

-- name: promo_group_profile
SELECT promo_group, count(*) AS households, avg(revenue) AS avg_annual_revenue, avg(trips) AS avg_trips,
       sum(revenue) / sum(trips) AS avg_basket, sum(revenue) AS revenue
FROM dim_household GROUP BY 1 ORDER BY 3 DESC;

-- name: campaign_performance
SELECT c.campaign_id, c.campaign_type, c.start_date, c.end_date, c.fully_observed,
       count(*) AS households_mailed, sum(m.redeemed) AS households_redeemed,
       avg(m.redeemed) AS redemption_rate, sum(m.redemptions) AS redemptions
FROM fact_mailing m JOIN dim_campaign c USING (campaign_id)
GROUP BY ALL ORDER BY 1;

-- name: campaign_type_performance
SELECT campaign_type, count(DISTINCT campaign_id) AS campaigns, count(*) AS mailings,
       sum(redeemed) AS mailings_redeemed, avg(redeemed) AS redemption_rate, sum(redemptions) AS redemptions
FROM fact_mailing JOIN dim_campaign USING (campaign_id) GROUP BY 1 ORDER BY 1;

-- name: redemption_already_buying
-- For each redemption: did the household already buy any product covered by that coupon in the
-- 12 weeks before? Uses redemptions with a full 12 weeks of history, matched to a purchase
-- that day. Broad coupons (hundreds of products) are shown apart.
WITH cover AS (
    SELECT coupon_upc, campaign_id, count(*) AS products_covered FROM bridge_coupon_product GROUP BY ALL
), hit AS (
    SELECT r.redemption_id, any_value(r.redemption_date) AS redemption_date,
           any_value(c.products_covered) AS products_covered,
           max(CASE WHEN l.sold_date = r.redemption_date THEN 1 ELSE 0 END) AS bought_that_day,
           max(CASE WHEN l.sold_date BETWEEN r.redemption_date - 84 AND r.redemption_date - 1 THEN 1 ELSE 0 END) AS bought_before,
           max(CASE WHEN l.sold_date BETWEEN r.redemption_date + 1 AND r.redemption_date + 84 THEN 1 ELSE 0 END) AS bought_after
    FROM fact_redemption r
    JOIN cover c USING (coupon_upc, campaign_id)
    JOIN bridge_coupon_product b USING (coupon_upc, campaign_id)
    LEFT JOIN fact_line l ON l.household_id = r.household_id AND l.product_id = b.product_id
    GROUP BY 1)
SELECT CASE WHEN grouping(CASE WHEN products_covered <= 100 THEN 1 ELSE 2 END) = 1 THEN 'All coupons'
            WHEN any_value(products_covered) <= 100 THEN 'Specific coupon (up to 100 products)'
            ELSE 'Broad coupon (over 100 products)' END AS coupon_scope,
       count(*) AS redemptions, avg(bought_before) AS already_buying,
       avg(bought_after) FILTER (WHERE bought_before = 0 AND redemption_date <= DATE '2017-10-08') AS new_buyers_repurchased,
       count(*) FILTER (WHERE bought_before = 0 AND redemption_date <= DATE '2017-10-08') AS new_buyers_observed
FROM hit
WHERE bought_that_day = 1 AND redemption_date >= DATE '2017-03-27'
GROUP BY ROLLUP (CASE WHEN products_covered <= 100 THEN 1 ELSE 2 END) ORDER BY 1;

-- name: discount_cost
-- Gross margin is NOT in the data (no cost of goods), so only discounts are reported.
SELECT CASE voucher_basket WHEN 1 THEN 'Voucher used' ELSE 'No voucher' END AS basket_type,
       sum(revenue) AS revenue, sum(loyalty_discount) AS loyalty_discount,
       sum(coupon_discount) AS coupon_discount, sum(coupon_match_discount) AS coupon_match_discount,
       sum(loyalty_discount + coupon_match_discount) / sum(revenue + loyalty_discount + coupon_match_discount) AS retailer_discount_rate
FROM fact_basket GROUP BY 1 ORDER BY 1;

-- name: revenue_concentration
WITH r AS (SELECT revenue, ntile(10) OVER (ORDER BY revenue DESC) AS decile FROM dim_household)
SELECT decile, count(*) AS households, sum(revenue) AS revenue,
       sum(revenue) / sum(sum(revenue)) OVER () AS revenue_share
FROM r GROUP BY 1 ORDER BY 1;
