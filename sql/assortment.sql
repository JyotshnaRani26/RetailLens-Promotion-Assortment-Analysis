-- @focus
SELECT p.product_id,p.household_key,p.basket_id,p.day,p.week_no,p.store_id,
       p.receipts,p.units,p.discounted::int AS deal,p.covered::int AS covered,
       coalesce(p.recorded_support,false)::int AS supported,
       d.commodity,d.subcommodity,d.pack_size,d.brand,d.manufacturer
FROM sales p JOIN product d USING(product_id)
WHERE d.focus_category
ORDER BY p.household_key,d.commodity,p.day,p.basket_id,p.product_id;
