# RetailLens | Promotion and assortment intelligence

Which promotions deserve a controlled test? Which low-selling products deserve a closer look before a range change? RetailLens uses observed shopping histories to answer both questions while keeping placement, redemption and spending separate.

## Data and scope

[dunnhumby’s The Complete Journey](https://www.dunnhumby.com/source-files/) represents two years of purchases by 2,500 frequent-shopping households at one retailer. The study covers soft drinks, fluid milk, eggs and tropical fruit for promotion and assortment decisions. Commercial totals retain the full panel. Household attributes are incomplete. The panel cannot describe all shoppers, competing retailers or stock availability.

## How the analysis works

| Layer | Responsibility |
|---|---|
| [PostgreSQL](sql/model.sql) | Load eight tables, preserve source rows, validate join cardinality and reconcile receipts before and after adding placement flags. |
| [Python](src) | Compare historical baselines, match campaign cohorts, quantify uncertainty and screen products for repeat demand and switching evidence. |
| [Power BI](powerbi) | Use a private import of approved columns and scoped DAX measures to explore category and rule choices. |
| [Tests](tests) | Exercise synthetic boundary cases, replay the database load and validate generated definitions. |

## Findings and decisions

- Participation changed substantially over time. Compare receipts per active household-week alongside totals before claiming growth.
- A positive promotion gap can disappear in later weeks or change sign with the baseline. Prioritize controlled tests over a ranking by apparent uplift.
- Campaign 18 warrants a holdout test. Limited matching coverage and residual imbalance make its positive contrast inconclusive.
- Some low-receipt products have repeat buyers. Check availability and alternatives before changing the range. Historical receipts describe past exposure and cannot predict lost sales.

## Report guide

Commercial Overview compares weekly activity and placement coverage. Hover over a point in any weekly series to see receipts, baskets, active households and placement coverage for the current segment. Unavailable coverage is marked explicitly. Promotion Intelligence separates the event week from the next four weeks. Campaigns shows redemption, matched changes and balance. Assortment Intelligence pairs receipt ranks with repeat and switching evidence. Decision Simulator compares five threshold choices with the default screen. Select an event in Promotion Intelligence or a product rank in Assortment Intelligence to inspect the evidence in place.

Use the [Windows setup and reproduction guide](docs/REPRODUCE.md) and [methods](docs/METHODS.md). The source report uses a placeholder for its data path. Obtain the matching archive directly from the publisher and build a separate private project before refreshing.

## Repository

- `sql/` contains role setup, ingestion checks, the relational model and reporting queries.
- `src/` contains qualification, analytical workflows, verification scripts and report generation.
- `powerbi/` contains data-free report and semantic model definitions.
- `tests/` contains unit and integration tests. Private validation requires the approved local source.
- `docs/` contains setup, methods and [publication boundaries](docs/SHARING.md).

No dataset or redistribution licence is supplied. Keep downloaded files, analytical outputs, screenshots and loaded reports outside version control. The study supports investigation and test design. There is no randomized proof of lift, proof of substitution or measured profit impact.
