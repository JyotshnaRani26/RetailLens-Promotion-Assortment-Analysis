# RetailLens | Promotion and assortment intelligence

**[Open the live dashboard](https://jyotshnarani26.github.io/RetailLens-Promotion-Assortment-Analysis/)** · No sign-in required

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

## Explore the dashboard

| Page | What to try |
|---|---|
| Commercial Overview | Choose a week and category, then switch between receipts, baskets and active households. Hover over a point or use the arrow keys to inspect the trend. Missing placement coverage is marked unavailable. |
| Promotion Intelligence | Compare the event week with the following four weeks. Group promotions by category or placement. Both views cover the same events. |
| Campaign Intelligence | Filter by campaign type and inspect a matched comparison. Check the uncertainty and group balance before interpreting the spending gap. |
| Assortment Intelligence | Sort product rank bands within a category and compare repeat buying across bands. |
| Decision Simulator | Change the five thresholds to compare review counts across 243 settings. Reset to return to the default screen. |

The [web edition](web/README.md) shows grouped findings. Some settings omit historical exposure and distinct household reach to limit what can be inferred by comparing similar groups. The original [Power BI project](powerbi) supports more detailed inspection with a private local import.

## Reproduce the analysis

Use the [Windows setup and reproduction guide](docs/REPRODUCE.md) and [methods](docs/METHODS.md). The source report uses a placeholder for its data path. Obtain the matching archive directly from the publisher and build a separate private project before refreshing.

## Repository

- `sql/` contains role setup, ingestion checks, the relational model and reporting queries.
- `src/` contains qualification, analytical workflows, verification scripts and report generation.
- `powerbi/` contains data-free report and semantic model definitions.
- `tests/` contains unit and integration tests. Private validation requires the approved local source.
- `web/` contains the dashboard source, four reviewed summary files and build checks.
- `docs/` contains setup, methods and the [original source publication review](docs/SHARING.md).

## Use and limitations

This non-commercial academic portfolio presents observational comparisons. They do not establish causal lift, substitution or profit impact. Historical exposure cannot predict lost sales.

The four summary files used by the public site are downloadable. Original data, household identifiers, transaction records, individual product records, detailed extracts and loaded reports remain private. Explicit written permission to redistribute derived findings has not been independently established. This repository grants no rights to the source dataset or other third-party material. See [dunnhumby’s terms](https://www.dunnhumby.com/terms-and-conditions/).
