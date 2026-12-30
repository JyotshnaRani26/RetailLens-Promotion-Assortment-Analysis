# Analytical methods

## Measures and grain

A transaction line represents a recorded item on a trip. Preserve decimal precision and signed adjustments. Report the retailer’s receipts because reimbursement can separate that amount from the customer's payment. Collapse merchandising entries to product, store and week flags before joining to purchases. A display and a mailer can occur together. Count their union once over covered receipts. Use all panel receipts for the negative-adjustment share. These indicators can overlap.

Respect the recorded retail weeks, including the short opening week. Sum weekly active households only when the intended unit is a household-week. A distinct count over a union requires membership information. The report uses exact lookups for a single week or all weeks and a single segment or all segments.

## Promotion comparison

Isolate one supported week with four clean purchase weeks on each side and enough older observations. Clean weeks require coverage, a purchase, no recorded placement and no price adjustment. Missing purchases do not establish zero demand. Conditioning on later activity can remove genuine declines.

Compare historical rules by early mean absolute error and evaluate later observations separately. Freeze the selected clean-history benchmark for the event and four subsequent weeks. The immediate gap subtracts one baseline from event receipts. The later gap subtracts four baselines from the next four weeks. Add these gaps once. Review alternative baselines, dependence on leading products and cluster support. Resample stores and weeks separately and withhold intervals with inadequate clusters. [Implementation](../src/promotions.py)

## Campaign comparison

Count one redeeming household–campaign pair even after multiple coupon uses. Keep eligible products separate from use records. Exclude overlapping assignments for the primary diagnostic. Match households within store using pre-campaign behavior and no replacement. Compare the change in weekly receipts within each pair. Bootstrap pairs, inspect pre-period trends, retention and standardized differences, and vary the matching constraints. A conditional interval omits selection into the matched subset and unknown targeting. [Implementation](../src/campaigns.py)

## Range review

Require enough observed activity to assess an item. Use each buyer's first observed purchase and a full 56-day follow-up opportunity. Count a later purchase day within that window once per buyer. Protect high repeat and the cumulative receipt core before evaluating weak demand. Check recency, buyer concentration and stability in the earlier observation window. Comparable switches require adjacent single-item category purchases, different days, the same store and a comparable pack. A switch does not establish substitution.

The simulator uses all combinations of five three-level rules. A disconnected settings table selects a single combination. Review and Candidate form the flagged set. The buyer lookup counts a person once across that set in each selected portfolio. The reset bookmark restores the five thresholds. Category scope is separate. [Rules](../src/assortment.py) · [Model](../src/bi_contract.py) · [Display measures](../src/report_metrics.py)
