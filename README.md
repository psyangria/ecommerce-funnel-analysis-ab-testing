# Where does the store lose shoppers, and what should it fix first?

An e-commerce product analytics project on 4.3 million events from the Google Merchandise Store.
**SQL (BigQuery) · Python · statistics · logistic regression · Power BI**

![Power BI dashboard, overview page](powerbi/screenshots/1-overview.png)

**Read next:** [Report](REPORT.md) · [Test design](docs/TEST_DESIGN.md) · [Power BI dashboard](powerbi/README.md) · [Methods and limits](docs/METHODS.md) · [Definitions](docs/DEFINITIONS.md)

## Problem

Only 1.28% of the store's sessions end in a purchase. The store needs to know where shoppers leave, which leak to fix first, and how to tell whether the fix worked.

## Path

**1. Check the data first.** The obvious analysis is view → cart → checkout → purchase. It says three in four viewers don't add to cart, so fix the product page. That advice would be wrong, because the cart step isn't tracked properly:

- Add-to-cart events are almost absent before 26 November, while checkouts carry on.
- They are **never** sent from the 33 most-viewed product pages: 0 events against 29,220 product views.
- 30% of sessions that reach checkout have no earlier cart event.

![Add-to-cart events are almost absent before 26 November](docs/img/tracking.png)

**2. Use only the steps that can be trusted.** Without the cart step, for December and January:

![Half of the sessions that begin checkout don't finish](docs/img/funnel.png)

**3. Look for what explains the changes.** The cart rate fell from 22.0% to 18.1% in the second half of January. One product page explains the whole fall: sessions starting on the Google Dino Game Tee went from 15 to 1,934, and only 3 such sessions added to cart in two months. Without it, the rate barely moved (22.1% to 21.3%).

![One product page explains the fall in late January](docs/img/one_product.png)

## Solution

| Order | Action | Why |
|---|---|---|
| 1 | **Fix the tracking** and add a daily alert on every funnel event | A test judged on this cart event could give the wrong answer |
| 2 | **Test the checkout** | Half of started checkouts aren't finished, both ends of the step are tracked, and the result measured is a purchase |
| 3 | Then test the listing pages | 72% of product-viewing sessions start there |

If checkout completion improved by 10%, the store would gain about 112 purchases a month, or $7,100 in recorded revenue. That is a scenario based on January, not a forecast. The test needs 1,459 users per group, or about 8 weeks in total.

Both tests are [fully designed](docs/TEST_DESIGN.md). **Neither has been run**, and the data shows where shoppers leave, not why.

## Also found

- **Returning sessions finish 62% of checkouts, first sessions 37%.** Returning is the strongest signal in a logistic model of who reaches checkout (odds ratio 2.13, 95% CI 1.99 to 2.28).
- **Checkout can't be predicted well** from what is known when a visitor first sees products (AUC 0.64). A more complex model did no better, so the simple one is kept.
- **Device, browser and country show no signal at all**, probably because Google obscures them. They are not used, so this project makes no claim about mobile.
- **Apparel brings in 44% of item revenue.**
- **82% of purchases from 26 January have no recorded value**, against 4% before. The fall in revenue is mostly missing data.

**Supplement:** the store data has no experiment, so [a separate page](docs/COOKIE_CATS.md) analyses a real A/B test from a mobile game.

## Run it

```bash
pip install -r requirements.txt
python -m pytest
python -m src.findings     # recompute every figure from data/results/
python -m src.figures      # redraw the charts
python -m src.powerbi      # rebuild the Power BI project
```

To start from the raw data, run these three files in the free [BigQuery sandbox](https://cloud.google.com/bigquery/docs/sandbox) and save each result as CSV: [`sql/run_all.sql`](sql/run_all.sql), [`sql/page_check.sql`](sql/page_check.sql) and [`sql/session_table.sql`](sql/session_table.sql). Then:

```bash
python -m src.sql_tools load all.csv pages.csv sessions.csv
```

For the supplement, download `cookie_cats.csv` from [Kaggle](https://www.kaggle.com/yufengsui/mobile-games-ab-testing) and run `python -m src.cookie_cats path/to/cookie_cats.csv`.

| Path | Contents |
|---|---|
| `sql/` | BigQuery queries, each opening with the question it answers |
| `src/` | Analysis, statistics, model, charts and the Power BI builder |
| `powerbi/` | Dashboard project: 6 pages, 21 tables, 34 measures |
| `data/results/` | Query outputs and computed figures |
| `tests/` | Queries tested on small made-up stores with known answers, and documents and dashboard checked against the results |

Data: [Google's GA4 sample](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset) and Cookie Cats (Tactile Entertainment, via Kaggle). Code: [MIT licence](LICENSE).
