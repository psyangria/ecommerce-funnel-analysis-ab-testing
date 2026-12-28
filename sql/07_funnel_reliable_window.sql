-- Question: does the ordered funnel hold by device and visitor type once logging is reliable?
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
, scoped AS (
  SELECT 'from 26 Nov' AS period, * FROM sessions WHERE day >= DATE '2020-11-26'
  UNION ALL SELECT 'Dec-Jan', * FROM sessions WHERE day >= DATE '2020-12-01'
)
SELECT
  period,
  IFNULL(device, '(unknown)') AS device,
  CASE WHEN session_number = 1 THEN 'first session'
    WHEN session_number > 1 THEN 'returning session' ELSE '(unknown)' END AS visitor,
  COUNT(*) AS sessions,
  SUM(o_view) AS view_item,
  SUM(o_cart) AS add_to_cart,
  SUM(o_checkout) AS begin_checkout,
  SUM(o_purchase) AS purchase
FROM scoped
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3
