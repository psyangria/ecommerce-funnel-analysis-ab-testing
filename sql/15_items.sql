-- Question: what was viewed and bought, and are product names and categories recorded consistently?
-- One row per item, category label and event, December and January. Python turns this into one
-- category per item, because the same item can carry different labels in different events.
SELECT
  IFNULL(item.item_name, '(blank)') AS item_name,
  IFNULL(item.item_category, '(blank)') AS item_category,
  event_name,
  COUNT(DISTINCT CONCAT(user_pseudo_id, '-', CAST((SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS STRING))) AS sessions,
  SUM(item.quantity) AS quantity,
  ROUND(SUM(item.item_revenue_in_usd), 2) AS revenue
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`, UNNEST(items) AS item
WHERE _TABLE_SUFFIX BETWEEN '20201201' AND '20210131'
  AND event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3
