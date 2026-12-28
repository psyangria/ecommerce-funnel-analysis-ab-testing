-- Question: what went wrong with revenue in late January: missing values, currency, or smaller orders?
WITH buys AS (
  SELECT
    PARSE_DATE('%Y%m%d', event_date) AS day,
    ecommerce.transaction_id AS transaction_id,
    ecommerce.purchase_revenue_in_usd AS usd,
    ecommerce.purchase_revenue AS local_revenue,
    (SELECT COALESCE(value.double_value, value.float_value, CAST(value.int_value AS FLOAT64))
      FROM UNNEST(event_params) WHERE key = 'value' LIMIT 1) AS value_param,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'currency' LIMIT 1) AS currency
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131' AND event_name = 'purchase'
)
SELECT
  day,
  IFNULL(currency, '(none)') AS currency,
  COUNT(*) AS purchase_events,
  COUNTIF(usd IS NULL) AS usd_missing,
  COUNTIF(usd = 0) AS usd_zero,
  COUNTIF(local_revenue > 0) AS local_present,
  COUNTIF(value_param > 0) AS value_param_present,
  COUNTIF(transaction_id IS NULL OR transaction_id = '(not set)') AS transaction_id_missing,
  ROUND(SUM(usd), 2) AS usd_total,
  ROUND(SUM(value_param), 2) AS value_param_total,
  ROUND(MAX(usd), 2) AS usd_max,
  ROUND(APPROX_QUANTILES(IF(usd > 0, usd, NULL), 4)[SAFE_OFFSET(1)], 2) AS usd_q1,
  ROUND(APPROX_QUANTILES(IF(usd > 0, usd, NULL), 4)[SAFE_OFFSET(2)], 2) AS usd_median,
  ROUND(APPROX_QUANTILES(IF(usd > 0, usd, NULL), 4)[SAFE_OFFSET(3)], 2) AS usd_q3
FROM buys
GROUP BY 1, 2
ORDER BY 1, 2
