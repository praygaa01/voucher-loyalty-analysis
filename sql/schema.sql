-- schema.sql : raw layer. One view per original file, nothing changed.
-- Run from the project root (src/build_database.py does this for you).
--
-- Relationships
--   raw_transactions.household_id -> raw_demographics.household_id  (801 of 2,469 households)
--   raw_transactions.product_id   -> raw_products.product_id
--   raw_campaigns.campaign_id     -> raw_campaign_descriptions.campaign_id
--   raw_coupons.campaign_id       -> raw_campaign_descriptions.campaign_id
--   raw_coupon_redemptions (household_id, campaign_id) -> raw_campaigns
--   raw_promotions (product_id, store_id, week)        -> raw_transactions
CREATE SCHEMA IF NOT EXISTS raw;
CREATE OR REPLACE VIEW raw.transactions          AS SELECT * FROM 'data/raw/transactions.parquet';
CREATE OR REPLACE VIEW raw.products              AS SELECT * FROM 'data/raw/products.parquet';
CREATE OR REPLACE VIEW raw.demographics          AS SELECT * FROM 'data/raw/demographics.parquet';
CREATE OR REPLACE VIEW raw.campaigns             AS SELECT * FROM 'data/raw/campaigns.parquet';
CREATE OR REPLACE VIEW raw.campaign_descriptions AS SELECT * FROM 'data/raw/campaign_descriptions.parquet';
CREATE OR REPLACE VIEW raw.coupons               AS SELECT * FROM 'data/raw/coupons.parquet';
CREATE OR REPLACE VIEW raw.coupon_redemptions    AS SELECT * FROM 'data/raw/coupon_redemptions.parquet';
CREATE OR REPLACE VIEW raw.promotions            AS SELECT * FROM 'data/raw/promotions.parquet';
