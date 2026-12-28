-- Question: can this data be trusted before any metric is computed?
WITH ev AS (
  SELECT
    user_pseudo_id,
    event_name,
    event_timestamp,
    event_date,
    device.category AS device,
    traffic_source.medium AS medium,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS session_id,
    ecommerce.transaction_id AS transaction_id,
    ecommerce.purchase_revenue_in_usd AS revenue
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
tx AS (
  SELECT transaction_id, COUNT(*) AS n
  FROM ev
  WHERE event_name = 'purchase' AND transaction_id IS NOT NULL AND transaction_id != '(not set)'
  GROUP BY transaction_id
)
SELECT 'total_events' AS check_name, COUNT(*) AS n FROM ev
UNION ALL SELECT 'distinct_users', COUNT(DISTINCT user_pseudo_id) FROM ev
UNION ALL SELECT 'days_covered', COUNT(DISTINCT event_date) FROM ev
UNION ALL SELECT 'null_user_id', COUNTIF(user_pseudo_id IS NULL) FROM ev
UNION ALL SELECT 'null_session_id', COUNTIF(session_id IS NULL) FROM ev
UNION ALL SELECT 'medium_deleted_or_other', COUNTIF(medium IN ('(data deleted)', '<Other>')) FROM ev
UNION ALL SELECT 'same_user_event_and_timestamp_repeats',
  COUNT(*) - COUNT(DISTINCT CONCAT(user_pseudo_id, '|', event_name, '|', CAST(event_timestamp AS STRING))) FROM ev
UNION ALL SELECT 'purchase_events', COUNTIF(event_name = 'purchase') FROM ev
UNION ALL SELECT 'purchase_missing_transaction_id',
  COUNTIF(event_name = 'purchase' AND (transaction_id IS NULL OR transaction_id = '(not set)')) FROM ev
UNION ALL SELECT 'purchase_missing_or_zero_revenue',
  COUNTIF(event_name = 'purchase' AND (revenue IS NULL OR revenue <= 0)) FROM ev
UNION ALL SELECT 'repeat_transaction_ids', SUM(n - 1) FROM tx
