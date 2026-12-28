-- Question: how long do steps take, and which factors go with adding to cart or checking out?
-- Run this one on its own: one row per session that viewed a product, December and January.
--
-- Columns are named by WHEN they are known, so a model can only use what came before its outcome:
--   at_view_*  known at the first product view      -> may be used to predict adding to cart
--   at_cart_*  known at the first cart after a view -> may be used to predict checkout
--   before_*   the same user's earlier sessions, counted only up to the start of this session
-- user_id is a plain number that stands in for the browser ID.
WITH ev AS (
  SELECT
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS session_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_number') AS session_number,
    PARSE_DATE('%Y%m%d', event_date) AS day,
    event_name,
    event_timestamp AS ts,
    device.category AS device,
    traffic_source.medium AS first_touch_medium
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
keyed AS (
  SELECT *, CONCAT(user_pseudo_id, '-', CAST(session_id AS STRING)) AS session_key
  FROM ev
  WHERE user_pseudo_id IS NOT NULL AND session_id IS NOT NULL
),
s1 AS (
  SELECT
    session_key,
    ANY_VALUE(user_pseudo_id) AS user_pseudo_id,
    MIN(day) AS day,
    MIN(device) AS device,
    MIN(first_touch_medium) AS first_touch_medium,
    MIN(session_number) AS session_number,
    MIN(IF(event_name = 'view_item', ts, NULL)) AS view_ts,
    MAX(IF(event_name = 'view_item', 1, 0)) AS any_view,
    MAX(IF(event_name = 'add_to_cart', 1, 0)) AS any_cart,
    MAX(IF(event_name = 'begin_checkout', 1, 0)) AS any_checkout,
    MAX(IF(event_name = 'purchase', 1, 0)) AS any_purchase
  FROM keyed
  GROUP BY session_key
),
-- Each step must happen at or after the previous one. ">=" and not ">": GA4 sends events in
-- batches, so consecutive steps can share a timestamp.
s2 AS (
  SELECT s1.session_key, MIN(k.ts) AS cart_ts
  FROM s1 JOIN keyed AS k ON k.session_key = s1.session_key
  WHERE k.event_name = 'add_to_cart' AND k.ts >= s1.view_ts
  GROUP BY s1.session_key
),
s3 AS (
  SELECT s2.session_key, MIN(k.ts) AS checkout_ts
  FROM s2 JOIN keyed AS k ON k.session_key = s2.session_key
  WHERE k.event_name = 'begin_checkout' AND k.ts >= s2.cart_ts
  GROUP BY s2.session_key
),
s4 AS (
  SELECT s3.session_key, MIN(k.ts) AS purchase_ts
  FROM s3 JOIN keyed AS k ON k.session_key = s3.session_key
  WHERE k.event_name = 'purchase' AND k.ts >= s3.checkout_ts
  GROUP BY s3.session_key
),
sessions AS (
  SELECT
    s1.*,
    IF(s1.view_ts IS NULL, 0, 1) AS o_view,
    IF(s2.cart_ts IS NULL, 0, 1) AS o_cart,
    IF(s3.checkout_ts IS NULL, 0, 1) AS o_checkout,
    IF(s4.purchase_ts IS NULL, 0, 1) AS o_purchase
  FROM s1
  LEFT JOIN s2 ON s2.session_key = s1.session_key
  LEFT JOIN s3 ON s3.session_key = s1.session_key
  LEFT JOIN s4 ON s4.session_key = s1.session_key
)
, raw AS (
  SELECT
    CONCAT(user_pseudo_id, '-', CAST((SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS STRING)) AS session_key,
    event_name,
    event_timestamp AS ts,
    geo.country AS country,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'page_title') AS page_title,
    items
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201201' AND '20210131'
),
starts AS (
  SELECT session_key, MIN(ts) AS start_ts FROM keyed GROUP BY 1
),
steps AS (
  SELECT s.*, st.start_ts, s2.cart_ts, s3.checkout_ts, s4.purchase_ts
  FROM sessions AS s
  JOIN starts AS st ON st.session_key = s.session_key
  LEFT JOIN s2 ON s2.session_key = s.session_key
  LEFT JOIN s3 ON s3.session_key = s.session_key
  LEFT JOIN s4 ON s4.session_key = s.session_key
  WHERE s.day >= DATE '2020-12-01' AND s.o_view = 1
),
first_product AS (
  SELECT
    t.session_key,
    ARRAY_AGG(r.items[SAFE_OFFSET(0)].item_name IGNORE NULLS ORDER BY r.ts LIMIT 1)[SAFE_OFFSET(0)] AS item_name,
    MAX(ARRAY_LENGTH(r.items)) AS products,
    MIN(SUBSTR(r.page_title, 1, 40)) AS page_title
  FROM steps AS t
  JOIN raw AS r ON r.session_key = t.session_key
  WHERE r.event_name = 'view_item' AND r.ts = t.view_ts
  GROUP BY 1
),
activity AS (
  SELECT
    t.session_key,
    MIN(IF(r.event_name = 'view_item' AND ARRAY_LENGTH(r.items) > 0, r.ts, NULL)) AS named_view_ts,
    MIN(r.country) AS country,
    COUNTIF(r.event_name = 'page_view' AND r.ts < t.view_ts) AS pages_before_view,
    COUNTIF(r.event_name = 'view_search_results' AND r.ts < t.view_ts) AS searches_before_view,
    COUNTIF(r.event_name = 'select_promotion' AND r.ts < t.view_ts) AS promos_before_view,
    COUNT(DISTINCT IF(r.event_name = 'view_item' AND r.ts <= t.cart_ts, r.ts, NULL)) AS product_views_to_cart
  FROM steps AS t
  JOIN raw AS r ON r.session_key = t.session_key
  GROUP BY 1
),
history AS (
  SELECT
    t.session_key,
    COUNT(DISTINCT IF(k.event_name = 'view_item', k.session_key, NULL)) AS views,
    COUNT(DISTINCT IF(k.event_name = 'purchase', k.session_key, NULL)) AS purchases
  FROM steps AS t
  JOIN keyed AS k ON k.user_pseudo_id = t.user_pseudo_id
  WHERE k.ts < t.start_ts AND k.session_key != t.session_key
  GROUP BY 1
)
SELECT
  DENSE_RANK() OVER (ORDER BY t.user_pseudo_id) AS user_id,
  t.day,
  t.device,
  t.session_number,
  t.first_touch_medium,
  IF(a.country = 'United States', 1, 0) AS in_us,
  p.item_name AS at_view_item,
  p.products AS at_view_products,
  p.page_title AS at_view_page,
  DIV(t.view_ts - t.start_ts, 1000000) AS at_view_seconds,
  a.pages_before_view AS at_view_pages,
  a.searches_before_view AS at_view_searches,
  a.promos_before_view AS at_view_promos,
  IFNULL(h.views, 0) AS before_view_sessions,
  IFNULL(h.purchases, 0) AS before_purchase_sessions,
  IF(t.o_cart = 1, a.product_views_to_cart, NULL) AS at_cart_product_views,
  DIV(t.cart_ts - t.view_ts, 1000000) AS at_cart_seconds,
  DIV(t.checkout_ts - t.cart_ts, 1000000) AS cart_to_checkout_seconds,
  DIV(t.purchase_ts - t.checkout_ts, 1000000) AS checkout_to_purchase_seconds,
  DIV(t.start_ts, 1000000) AS start_second,
  DIV(a.named_view_ts - t.view_ts, 1000000) AS named_view_delay_seconds,
  t.o_cart AS carted,
  t.o_checkout AS checked_out,
  t.o_purchase AS purchased
FROM steps AS t
JOIN activity AS a ON a.session_key = t.session_key
LEFT JOIN first_product AS p ON p.session_key = t.session_key
LEFT JOIN history AS h ON h.session_key = t.session_key
ORDER BY user_id, day
