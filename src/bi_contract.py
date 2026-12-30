"""Column allowlist and relationship contract for the private import."""
# Text, whole numbers and decimals. Keep keys that identify households out of this contract.
FIELDS = {
    'Trade': ('Segment','Week','receipts supported covered_receipts discount_receipts'),
    'Totals': ('Segment','Week buyers baskets',''),
    'Focus': ('Category','bit',''),
    'Flow': ('Category Eligibility','events',''),
    'Episodes': ('Category Mechanism Signal','Event Week','actual baseline post_gap net'),
    'Profile': ('','Event Offset','observed'),
    'Mechanisms': ('Category Channel','estimated stores','uplift store_lo store_hi leading_sku_share'),
    'Robustness': ('Category Screen Method','events','ratio_gap'),
    'Offers': ('Type','Campaign recipients redeeming redemptions overlap eligible available_controls pairs observed_days duration',
               'diagnostic_gap diagnostic_low diagnostic_high max_after retention'),
    'Products': ('Category SKU Peer DefaultState Pack','Rank buyers eligible_buyers switchers observed_weeks weeks_since',
                 'receipts penetration share repeat_rate cumulative top_buyer_share receipt_pct'),
    'Cases': ('SKU Result Reason','scenario','exposure'),
    'Reach': ('','scenario bits affected',''),
    'Settings': ('','scenario Cut Minimum Weak Peers Loyal','')
}
EDGES = [('Flow','Category','Focus','Category'),('Episodes','Category','Focus','Category'),
         ('Mechanisms','Category','Focus','Category'),('Robustness','Category','Focus','Category'),
         ('Profile','Event','Episodes','Event'),('Products','Category','Focus','Category'),
         ('Cases','SKU','Products','SKU')]
