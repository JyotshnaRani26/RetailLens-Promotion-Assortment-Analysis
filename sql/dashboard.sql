-- @panel
-- Keep distinct counts within supported grains. Never persist basket or household keys.
SELECT coalesce(nullif(btrim(department),''),'Unknown') || ' / ' ||
 coalesce(nullif(btrim(commodity),''),'Unknown') segment,
 week_no, sum(receipts) receipts, sum(supported_receipts) supported,
 coalesce(sum(receipts) filter(where covered),0) covered_receipts,
 coalesce(sum(receipts) filter(where discounted),0) discount_receipts,
 count(distinct household_key) buyers,count(distinct basket_id) baskets
FROM sales JOIN product USING(product_id)
GROUP BY GROUPING SETS ((segment,week_no),(segment),())
ORDER BY 1,2;
