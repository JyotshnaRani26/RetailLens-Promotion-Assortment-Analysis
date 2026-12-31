# RetailLens web presentation

This is the aggregate edition of the RetailLens academic portfolio. It uses React, TypeScript, Vite and Apache ECharts. The original [Power BI definitions](../powerbi) remain independent of the browser interface.

## Run locally

Use Node.js 22.12 or later in the 22 series. From the web directory run the following commands.

```sh
npm ci --ignore-scripts
npm run build
npm run preview
```

Open the project path printed by Vite. The production site reads four static summary files. It requires no login, database connection or application server. On Windows with Microsoft Edge installed, `npm test` checks the production build in desktop and simulated phone viewports.

## Interpreting the dashboard

- Commercial Overview compares selected high-participation categories with the panel. Displayed categories had at least 20 active households every week. The panel includes other categories, including coupon-coded segments. Distinct counts are looked up for the exact scope. Missing coverage is unavailable.
- Promotion Intelligence pools complete histories by either placement or category. The two views overlap. The waterfall adds the event-week difference and the following four weeks. These comparisons cannot establish incremental revenue.
- Campaign Intelligence compares assignment-level participation across types. The individual campaign summaries require at least 30 matched pairs, 50 recipients and 10 redeeming pairs. Intervals are conditional on the match. Type totals include campaigns outside this screen.
- Assortment Intelligence presents rank bands within each category. The scatter shows mean receipt percentile and the unweighted mean of defined product repeat rates. Individual ranks and substitute links stay private. Bands contain at least 15 products and means require at least ten measured products.
- Decision Simulator shows category decision counts across all choices. Distinct reach is precomputed for the entire portfolio. Exposure describes historical receipts. A dash suppresses sensitive comparisons between similar portfolios. A candidate requires review.

## Publication controls

The presentation contains no raw data, household keys, transaction records, individual product or event files, or loaded Power BI models. The release process checks the file inventory, fingerprints, supported group sizes and sensitive patterns before packaging. Only the compiled site is uploaded. Data displayed by a static site are downloadable.

Data source and study context are described in [dunnhumby’s The Complete Journey](https://www.dunnhumby.com/source-files/). This project does not grant a licence to the source dataset. For the original calculations, see the [analytical methods](../docs/METHODS.md) and [reproduction instructions](../docs/REPRODUCE.md).