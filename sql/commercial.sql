-- @weeks
SELECT week_no,min(day) first_day,max(day) last_day,count(*) AS lines,
 count(distinct basket_id) baskets,count(distinct household_key) buyers,
 sum(receipts) receipts,sum(supported_receipts) supported,
 sum(receipts) filter(where covered) AS covered_receipts,
 sum(receipts) filter(where discounted) AS discount_receipts
FROM sales GROUP BY 1 ORDER BY 1;

-- @periods
SELECT (day-1)/28+1 period_no,min(day) first_day,max(day) last_day,
 sum(receipts) receipts,count(distinct basket_id) baskets,
 count(distinct household_key) buyers
FROM purchase GROUP BY 1 ORDER BY 1;

-- @departments
SELECT department,sum(receipts) receipts,count(distinct household_key) buyers,
 count(distinct product_id) skus FROM purchase JOIN product USING(product_id)
 GROUP BY 1 ORDER BY receipts DESC,1;

-- @categories
SELECT department,commodity,count(*) AS lines,count(distinct product_id) skus,
 count(distinct household_key) buyers,count(distinct basket_id) trips,
 sum(receipts) receipts,sum(supported_receipts) supported,
 coalesce(sum(receipts) filter(where covered),0) covered_receipts,
 sum(receipts) filter(where discounted) discounted_receipts
FROM sales JOIN product USING(product_id) GROUP BY 1,2 ORDER BY receipts DESC,1,2;

-- @stores
SELECT store_id,count(distinct household_key) buyers,count(distinct basket_id) trips,
 sum(receipts) receipts,sum(supported_receipts) supported, count(distinct week_no) active_weeks,
 count(distinct week_no) filter(where covered) covered_weeks
FROM sales GROUP BY 1 ORDER BY receipts DESC,1;

-- @products
SELECT product_id,department,commodity,brand,subcommodity,pack_size,
 sum(receipts) receipts,count(*) AS lines,count(distinct household_key) buyers
FROM purchase JOIN product USING(product_id) GROUP BY 1,2,3,4,5,6 ORDER BY receipts DESC,1;

-- @signals
SELECT CASE WHEN NOT covered THEN 'uncovered' WHEN on_display AND in_mailer THEN 'both'
 WHEN on_display THEN 'display' WHEN in_mailer THEN 'mailer' ELSE 'no_record' END signal,
 (retail_discount<0)::int loyalty,(manufacturer_discount<0)::int coupon,
 (match_discount<0)::int matched,count(*) AS lines,sum(receipts) receipts,
 count(distinct basket_id) baskets,count(distinct household_key) buyers
FROM sales GROUP BY 1,2,3,4 ORDER BY 1,2,3,4;

-- @basket_mix
WITH sizes AS (SELECT basket_id,count(*) items,count(distinct (department,commodity)) categories,
 sum(receipts) receipts FROM purchase JOIN product USING(product_id) GROUP BY 1)
SELECT items,categories,count(*) baskets,sum(receipts) receipts FROM sizes GROUP BY 1,2 ORDER BY 1,2;

-- @households
WITH hh AS (
 SELECT household_key,count(distinct basket_id) trips,count(*) AS lines,
 count(distinct product_id) breadth,711-max(day) recency,sum(receipts) receipts,
 count(*) filter(where discounted) discount_lines,count(*) filter(where covered) covered_lines,
 count(*) filter(where recorded_support) support_lines
 FROM sales GROUP BY 1)
SELECT hh.*,has_demographics::int demo,
 coalesce(redemptions,0) redemptions,coalesce(memberships,0) memberships
FROM hh JOIN household USING(household_key)
LEFT JOIN (SELECT household_key,count(*) redemptions FROM redemption GROUP BY 1) r USING(household_key)
LEFT JOIN (SELECT household_key,count(*) memberships FROM membership GROUP BY 1) m USING(household_key)
ORDER BY household_key;

-- @focus_buyers
WITH b AS (
 SELECT commodity,household_key,count(distinct basket_id) trips,
 count(distinct product_id) skus,count(distinct brand) brands,
 count(distinct week_no) weeks,sum(receipts) receipts
 FROM purchase JOIN product USING(product_id) WHERE focus_category GROUP BY 1,2)
SELECT commodity,count(*) buyers,avg(trips) trips_per_buyer,
 count(*) filter(where trips>=2) repeats,
 count(*) filter(where trips>=2 and skus=1) same_sku,
 count(*) filter(where trips>=2 and brands=1) same_brand_class
FROM b GROUP BY 1 ORDER BY 1;

-- @focus_weeks
SELECT commodity,week_no,sum(receipts) receipts,count(distinct basket_id) trips,
 count(distinct household_key) buyers,sum(supported_receipts) supported,
 sum(receipts) filter(where discounted) discounted_receipts
FROM sales JOIN product USING(product_id) WHERE focus_category GROUP BY 1,2 ORDER BY 1,2;

-- @week_scope
SELECT store_id,week_no FROM store_week ORDER BY 1,2;

-- @item_weeks
SELECT product_id,store_id,week_no,sum(receipts) receipts,sum(units) units,
 sum(least(retail_discount,0)+match_discount) retailer_adjustment,
 sum(manufacturer_discount) manufacturer_adjustment,
 bool_or(retail_discount<>0 OR manufacturer_discount<>0 OR match_discount<>0)::int adjusted,
 count(*) lines,count(distinct household_key) buyers
FROM purchase JOIN product USING(product_id) WHERE focus_category
GROUP BY 1,2,3 ORDER BY 1,2,3;

-- @support_runs
WITH sequence AS (
 SELECT m.*,week_no-row_number() over(partition by product_id,store_id order by week_no) grp
 FROM merchandising m WHERE product_id IN (SELECT product_id FROM product WHERE focus_category))
SELECT product_id,store_id,min(week_no) start_week,max(week_no) end_week,
 count(*) weeks,count(*) filter(where on_display) displays,count(*) filter(where in_mailer) mailers,
 count(*) filter(where on_display and in_mailer) joint
FROM sequence GROUP BY product_id,store_id,grp ORDER BY 1,2,3;

-- @focus_products
SELECT product_id,commodity,subcommodity,pack_size FROM product WHERE focus_category ORDER BY 1;
