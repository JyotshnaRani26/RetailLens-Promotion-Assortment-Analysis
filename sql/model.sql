-- Raw columns retain lexical values. Prices are parsed as unrestricted numeric.
CREATE VIEW staging.purchase AS
SELECT source_row, household_key, basket_id, product_id, store_id,
       day::integer AS day, week_no::integer AS week_no, trans_time::integer AS hhmm,
       quantity::integer AS units, sales_value::numeric AS receipts,
       retail_disc::numeric AS retail_discount, coupon_disc::numeric AS manufacturer_discount,
       coupon_match_disc::numeric AS match_discount,
       sales_value::numeric + coupon_disc::numeric AS payment_candidate,
       retail_disc::numeric > 0 AS unexpected_retail_sign,
       quantity::integer = 0 AS zero_units, sales_value::numeric = 0 AS zero_sales,
       week_no::integer <> 1 + (day::integer + 1)/7 AS calendar_mismatch
FROM raw.transaction_data;

CREATE VIEW staging.product AS
SELECT product_id, manufacturer, brand, nullif(btrim(department),'') AS department,
       nullif(btrim(commodity_desc),'') AS commodity,
       nullif(btrim(sub_commodity_desc),'') AS subcommodity,
       nullif(btrim(curr_size_of_product),'') AS pack_size
FROM raw.product;

CREATE VIEW staging.coupon_mapping AS
SELECT campaign, coupon_upc, product_id, count(*) AS source_count
FROM raw.coupon GROUP BY 1,2,3;

CREATE VIEW staging.placement AS
SELECT product_id, store_id, week_no::integer AS week_no, display, mailer
FROM raw.causal_data;

CREATE TABLE analytics.product AS
SELECT *, pack_size IS NULL AS missing_size,
       coalesce((department='GROCERY' AND commodity IN ('EGGS','FLUID MILK PRODUCTS','SOFT DRINKS'))
                OR (department='PRODUCE' AND commodity='TROPICAL FRUIT'),false) AS focus_category
FROM staging.product;
ALTER TABLE analytics.product ADD PRIMARY KEY(product_id);

CREATE TABLE analytics.household AS
SELECT h.household_key, d.source_row IS NOT NULL AS has_demographics,
       d.classification_1, d.classification_2, d.classification_3, d.classification_4,
       d.classification_5, d.homeowner_desc, d.kid_category_desc
FROM (SELECT DISTINCT household_key FROM raw.transaction_data) h
LEFT JOIN raw.hh_demographic d USING(household_key);
ALTER TABLE analytics.household ADD PRIMARY KEY(household_key);

CREATE TABLE analytics.store AS SELECT DISTINCT store_id FROM raw.transaction_data;
ALTER TABLE analytics.store ADD PRIMARY KEY(store_id);
CREATE TABLE analytics.calendar AS
SELECT day, 1+(day+1)/7 AS week_no, day<=711 AS in_panel
FROM generate_series(1,719) day;
ALTER TABLE analytics.calendar ADD PRIMARY KEY(day);

CREATE TABLE analytics.campaign AS
SELECT campaign, description AS campaign_type, start_day::integer AS start_day,
       end_day::integer AS end_day, end_day::integer>711 AS truncated_followup FROM raw.campaign_desc;
ALTER TABLE analytics.campaign ADD PRIMARY KEY(campaign),
 ADD FOREIGN KEY(start_day) REFERENCES analytics.calendar,
 ADD FOREIGN KEY(end_day) REFERENCES analytics.calendar, ADD CHECK(start_day<=end_day);

CREATE TABLE analytics.membership AS SELECT household_key,campaign FROM raw.campaign_table;
ALTER TABLE analytics.membership ADD PRIMARY KEY(household_key,campaign),
 ADD FOREIGN KEY(household_key) REFERENCES analytics.household,
 ADD FOREIGN KEY(campaign) REFERENCES analytics.campaign;
CREATE TABLE analytics.offer AS SELECT DISTINCT campaign,coupon_upc FROM raw.coupon;
ALTER TABLE analytics.offer ADD PRIMARY KEY(campaign,coupon_upc),
 ADD FOREIGN KEY(campaign) REFERENCES analytics.campaign;
CREATE TABLE analytics.eligibility AS SELECT * FROM staging.coupon_mapping;
ALTER TABLE analytics.eligibility ADD PRIMARY KEY(campaign,coupon_upc,product_id),
 ADD FOREIGN KEY(campaign,coupon_upc) REFERENCES analytics.offer,
 ADD FOREIGN KEY(product_id) REFERENCES analytics.product;
CREATE TABLE analytics.redemption AS
SELECT household_key,campaign,coupon_upc,day::integer AS day FROM raw.coupon_redempt;
ALTER TABLE analytics.redemption ADD PRIMARY KEY(household_key,campaign,coupon_upc,day),
 ADD FOREIGN KEY(household_key,campaign) REFERENCES analytics.membership,
 ADD FOREIGN KEY(campaign,coupon_upc) REFERENCES analytics.offer,
 ADD FOREIGN KEY(day) REFERENCES analytics.calendar;

-- Record store reporting separately from support for an individual item.
CREATE TABLE analytics.store_week AS
SELECT store_id,week_no,count(*) AS placements FROM staging.placement GROUP BY 1,2;
ALTER TABLE analytics.store_week ADD PRIMARY KEY(store_id,week_no),
 ADD FOREIGN KEY(store_id) REFERENCES analytics.store;

-- Keep complete history virtual. Preserve individual location combinations in raw.
CREATE VIEW analytics.merchandising AS
SELECT product_id,store_id,week_no,bool_or(display<>'0') AS on_display,
       bool_or(mailer<>'0') AS in_mailer,count(*) AS placements
FROM staging.placement GROUP BY 1,2,3;

CREATE TABLE analytics.purchase AS
SELECT *, payment_candidate < 0 AS negative_payment,
       receipts/nullif(units,0) AS receipts_per_unit,
       retail_discount<0 OR manufacturer_discount<0 OR match_discount<0 AS discounted
FROM staging.purchase;
ALTER TABLE analytics.purchase ADD PRIMARY KEY(basket_id,product_id),
 ADD FOREIGN KEY(product_id) REFERENCES analytics.product,
 ADD FOREIGN KEY(household_key) REFERENCES analytics.household,
 ADD FOREIGN KEY(store_id) REFERENCES analytics.store,
 ADD FOREIGN KEY(day) REFERENCES analytics.calendar,
 ADD CHECK(NOT calendar_mismatch);
CREATE INDEX purchase_household_day ON analytics.purchase(household_key,day);
CREATE INDEX purchase_item_week ON analytics.purchase(product_id,store_id,week_no);
ANALYZE analytics.purchase;

-- Only the intersection of purchases and placements needs a persistent lookup.
CREATE TABLE analytics.observed_support AS
WITH observed AS (SELECT DISTINCT product_id,store_id,week_no FROM analytics.purchase)
SELECT product_id,store_id,week_no,bool_or(display<>'0') AS on_display,
       bool_or(mailer<>'0') AS in_mailer,count(*) AS placements
FROM staging.placement JOIN observed USING(product_id,store_id,week_no)
GROUP BY 1,2,3;
ALTER TABLE analytics.observed_support ADD PRIMARY KEY(product_id,store_id,week_no),
 ADD FOREIGN KEY(store_id,week_no) REFERENCES analytics.store_week,
 ADD FOREIGN KEY(product_id) REFERENCES analytics.product;

CREATE VIEW analytics.sales AS
SELECT p.*, w.placements IS NOT NULL AS covered, s.on_display, s.in_mailer,
       CASE WHEN w.placements IS NOT NULL THEN coalesce(s.on_display OR s.in_mailer,false) END AS recorded_support,
       CASE WHEN s.on_display OR s.in_mailer THEN receipts ELSE 0 END AS supported_receipts
FROM analytics.purchase p LEFT JOIN analytics.store_week w USING(store_id,week_no)
LEFT JOIN analytics.observed_support s USING(product_id,store_id,week_no);

CREATE VIEW analytics.basket AS
SELECT basket_id,household_key,store_id,day,sum(receipts) AS receipts,
       sum(payment_candidate) AS candidate_total,count(*) AS line_count
FROM analytics.purchase GROUP BY 1,2,3,4;
CREATE VIEW analytics.trip_history AS
SELECT *,day-lag(day) OVER (PARTITION BY household_key ORDER BY day,basket_id) AS gap_days
FROM analytics.basket;

GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO retaillens_app;
