-- @campaigns
SELECT campaign::int,campaign_type,start_day,end_day FROM campaign ORDER BY 1;

-- @members
SELECT campaign::int,household_key FROM membership ORDER BY 1,2;

-- @uses
SELECT campaign::int,day,household_key,coupon_upc FROM redemption ORDER BY 1,2,3,4;

-- @offer_detail
WITH o AS (
 SELECT campaign,coupon_upc,count(*) products,count(distinct (department,commodity)) categories
 FROM eligibility JOIN product USING(product_id) GROUP BY 1,2
), r AS (
 SELECT campaign,coupon_upc,count(*) uses,count(distinct household_key) redeemers,
 min(day) first_use,max(day) last_use FROM redemption GROUP BY 1,2
)
SELECT campaign::int,coupon_upc,products,categories,coalesce(uses,0) uses,
 coalesce(redeemers,0) redeemers,first_use,last_use FROM o LEFT JOIN r USING(campaign,coupon_upc)
 ORDER BY 1,2;

-- @daily
SELECT household_key,day,sum(receipts) receipts,count(distinct basket_id) trips,
 count(*) AS lines,count(*) filter(where discounted) discounted_lines,
 coalesce(sum(receipts) filter(where focus_category),0) focus_receipts,
 coalesce(sum(receipts) filter(where department='GROCERY' and commodity='FLUID MILK PRODUCTS'),0) milk,
 coalesce(sum(receipts) filter(where department='GROCERY' and commodity='EGGS'),0) eggs,
 coalesce(sum(receipts) filter(where department='GROCERY' and commodity='SOFT DRINKS'),0) drinks,
 coalesce(sum(receipts) filter(where department='PRODUCE' and commodity='TROPICAL FRUIT'),0) fruit
FROM purchase JOIN product USING(product_id) GROUP BY 1,2 ORDER BY 1,2;

-- @pool
WITH items AS (SELECT DISTINCT campaign, product_id FROM eligibility)
SELECT i.campaign::int,p.household_key,
 coalesce(sum(receipts) filter(where day<start_day),0) pre_pool,
 coalesce(sum(receipts) filter(where day>=start_day),0) during_pool
FROM items i JOIN campaign USING(campaign) JOIN purchase p USING(product_id)
WHERE day between start_day-56 and end_day
GROUP BY 1,2 ORDER BY 1,2;

-- @home
SELECT campaign::int, household_key,store_id FROM (
 SELECT c.campaign,p.household_key,p.store_id,
 row_number() OVER (partition by c.campaign,p.household_key ORDER BY count(distinct basket_id) DESC,p.store_id) rank_store
 FROM campaign c JOIN purchase p ON p.day BETWEEN c.start_day-56 AND c.start_day-1
 GROUP BY 1,2,3
) t WHERE rank_store=1 ORDER BY 1,2;
