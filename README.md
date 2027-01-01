# RetailLens | Retail promotions and product assortment

**[Open the live dashboard →](https://jyotshnarani26.github.io/RetailLens-Promotion-Assortment-Analysis/)** · No sign-in required

A grocery category manager has two decisions to make. Did an offer generate extra demand or bring purchases forward? Which slow-selling products still matter to regular buyers?

[![RetailLens Commercial Overview showing weekly receipts, household participation and category contribution](docs/dashboard.png)](https://jyotshnarani26.github.io/RetailLens-Promotion-Assortment-Analysis/)

## Scale and scope

- Loaded **39,609,514 records** from eight source tables into PostgreSQL. Verified that joining merchandising data preserved **2,595,732 transaction lines** and **$8,057,463.08 in retailer receipts**.
- Tracked **276,484 baskets** from **2,500 households** over **102 retail weeks**. The commercial view covers the full panel. Promotion and assortment analysis focuses on soft drinks, fluid milk, eggs and tropical fruit.

## What the analysis suggests

| Business question | Evidence | Recommended action |
|---|---|---|
| Is spending growing? | Active households rose from 88 in the short opening week to 1,319 in week 20. | Compare receipts per active household across full weeks before calling a sales increase sustained growth. |
| Which promotions held up? | In **14 of 142** qualifying events, receipts beat the baseline during the promotion but the cumulative gap fell to zero or below over the event and following four weeks. | Flag possible purchase timing shifts. Test repeat promotions with a comparison group and track the weeks after the offer. |
| Should Campaign 18 be expanded? | The matched difference in weekly receipt changes was **+$10.49** per household. Only 58 of 421 eligible recipients were matched, and the groups still differed before the campaign. | Run a randomized holdout before expanding the offer. |
| Which products need review? | The default screen flagged **277 of 2,359 products**. Those products accounted for $28,101.30 in historical receipts across 1,794 distinct households. | Check availability, repeat buying and alternatives before removing products. Historical exposure cannot predict lost sales. |

**Try the [Decision Simulator](https://jyotshnarani26.github.io/RetailLens-Promotion-Assortment-Analysis/#simulator).** From the defaults, lower **Switchers** from 3 to 2. Two products move from Review to Candidate. The flagged total stays at 277 because it includes both groups.

## How the analysis works

```text
Private source files → PostgreSQL → Python analysis
                                      ├─ Power BI and DAX · private imports
                                      └─ Reviewed summaries → GitHub Pages
```

**Join and calendar checks.** Repeated coupon mappings could inflate eligibility counts. Multiple display and mailer records could duplicate sales. The [SQL model](sql/model.sql) groups eligibility by campaign, coupon and product, then combines placements at product–store–week level before joining purchases. The first retail week lasts five days. The model uses recorded weeks so purchases stay aligned with promotions.

| Dashboard page | Method and interaction |
|---|---|
| [Commercial Overview](https://jyotshnarani26.github.io/RetailLens-Promotion-Assortment-Analysis/#overview) | Switch between receipts, baskets and active households. Inspect a week to see coverage and exact distinct counts. |
| [Promotion Intelligence](https://jyotshnarani26.github.io/RetailLens-Promotion-Assortment-Analysis/#promotions) | Compare category or placement groups against historical baselines selected by mean absolute error. Inspect event-week and subsequent gaps separately. |
| [Campaign Intelligence](https://jyotshnarani26.github.io/RetailLens-Promotion-Assortment-Analysis/#campaigns) | Compare changes for recipients and similar shoppers matched within stores. Inspect group balance and bootstrap intervals from resampled pairs. |
| [Assortment Intelligence](https://jyotshnarani26.github.io/RetailLens-Promotion-Assortment-Analysis/#assortment) | Sort product rank bands by receipts or repeat buying within a 56-day follow-up window. |
| [Decision Simulator](https://jyotshnarani26.github.io/RetailLens-Promotion-Assortment-Analysis/#simulator) | Vary five thresholds across **243 combinations** and compare decisions with the default screen. |

[Analytical methods](docs/METHODS.md) · [Source checks](src/pipeline.py) · [Web dashboard guide](web/README.md)

## Repository and reproduction

| Location | Contents |
|---|---|
| [sql/](sql) · [src/](src) | PostgreSQL model, Python ingestion and analysis with pandas, NumPy and SciPy |
| [powerbi/](powerbi) | Data-free report and semantic model definitions with DAX measures |
| [web/](web) | React, TypeScript, ECharts and Vite application with reviewed aggregate findings |
| [tests/](tests) · [docs/](docs) | Validation tests, methods and setup instructions |

To run the dashboard locally with Node.js 22.12 or later in the 22 series, start at the repository root.

```sh
cd web
npm ci --ignore-scripts
npm run build
npm run preview
```

For the full analysis, follow the [Windows reproduction guide](docs/REPRODUCE.md) with a separately obtained copy of the dataset.

## Data and limitations

This non-commercial academic case study uses [dunnhumby’s The Complete Journey](https://www.dunnhumby.com/source-files/). The panel covers frequent shoppers at one retailer. Receipts can differ from shopper payments. Observed comparisons cannot establish causal lift, substitution or profit impact.

The public summaries are downloadable. Some scenario totals are withheld to limit disclosure. Source data, household identifiers, transaction and individual product records, and loaded reports remain private. Explicit written permission for public redistribution of derived findings has not been independently established. See [publication boundaries](docs/SHARING.md).
