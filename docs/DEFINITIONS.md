# Definitions

## Basic terms

| Term | Meaning here |
|---|---|
| User | One browser or device (`user_pseudo_id`). One person can be several users |
| Session | One visit: `user_pseudo_id` combined with `ga_session_id`. A session that crosses midnight counts once, on the day it started |
| In order | Each step's event has the same time as, or a later time than, the step before it, in the same session |
| Repeated events | Counted once per session. The first valid one is used |
| Missing event | The session stops at the step before it, even if a later step was logged |
| Product view | Any `view_item` event. Usually a page listing several products |
| Listing page | A page whose product views carry products, including the home page and search results |
| Product page | A page for one product. Its product views carry no products |
| First source | The source that first brought the user, not the last click |
| New user, confirmed | Has a `first_visit` event on their first day in the data |
| Returning session | The browser's second or later session. It doesn't mean an earlier purchase |

## Metrics

| Metric | Calculation |
|---|---|
| Purchase rate | Sessions with a purchase ÷ all sessions |
| Checkout completion | Sessions with a purchase ÷ sessions with a checkout |
| Cart rate | Sessions with an add to cart after a product view ÷ sessions with a product view |
| View → cart | Sessions with an add to cart after a product view ÷ sessions with a product view |
| Cart → checkout | Sessions with a checkout after that cart ÷ sessions with a cart after a view |
| Checkout → purchase | Sessions with a purchase after that checkout ÷ sessions reaching checkout in order |
| Week N retention | Users active on days 7N to 7N+6 after their first day ÷ users in the cohort. Shown only if the whole cohort was observed for that week |
| Repeat buyer | A user with a purchase in more than one session, 1 November to 31 January |
| Revenue per purchase | Recorded revenue in US$ ÷ sessions with a purchase |
| Average order value | Recorded revenue in US$ ÷ purchases with a recorded value |

## Data

- **Source:** `bigquery-public-data.ga4_obfuscated_sample_ecommerce`
- **Dates:** 1 November 2020 to 31 January 2021, 92 days
- **Size:** 4,295,584 events from 270,154 users. This is the full table, before any filtering.

## Result files

| File in `data/results/` | One row per | Columns to know |
|---|---|---|
| `00_data_quality` | Check | `n`: events, users or days, depending on the check |
| `01_daily_kpis` | Day | `purchase_sessions`, `revenue` |
| `02_funnel` | Counting method | One column per step |
| `03_funnel_by_segment` | Segment | Steps in order, plus `any_checkout`, `any_checkout_and_purchase`, `any_purchase` in any order |
| `04_no_cart_buyers` | Combination of month, device and events seen | `cart_in_earlier_session`: 1 if the user added to cart before this purchase, in another session |
| `05_event_coverage_daily` | Day | Sessions with each event, in any order |
| `06_retention` | Population, cohort week and week number | `cohort_users`, `active_users` |
| `07_funnel_reliable_window` | Period, device and visitor type | Steps in order |
| `08_revenue_checks` | Day and currency | `usd_zero`: purchases with no value. `transaction_id_missing` |
| `09_event_volume_daily` | Day and event name | `events` |
| `10_repeat_buyers` | User type and number of purchasing sessions | `users` |
| `11_test_traffic` | Test | Users entering on 4–24 January, and how many reached each later step within 7 days |
| `12_user_patterns` | Pattern of funnel counts | `users`: how many share the pattern. Group 1 is desktop or first session, group 2 is mobile or returning session |
| `13_funnel_cube` | Day, device, visitor type and first source | Steps in order, and `any_…` in any order. Feeds the dashboard |
| `14_segments` | Segment | Steps in order, December and January |
| `15_items` | Product, category and event | `sessions`, `quantity`, `revenue` |
| `page_check` | Event, week, page title and number of products attached | `events`, `first_in_session` |
| `sessions.csv.gz` | Session with a product view, December and January | `at_view_…` columns are known at the first product view. User IDs are replaced by numbers |
| `findings.json`, `cookie_cats.json` | – | Every figure quoted in the documents |
