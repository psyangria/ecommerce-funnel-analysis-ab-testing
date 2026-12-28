-- Question: did other events change when add_to_cart started, or was it renamed or device-specific?
SELECT
  PARSE_DATE('%Y%m%d', event_date) AS day,
  event_name,
  COUNT(*) AS events,
  COUNTIF(device.category = 'desktop') AS desktop,
  COUNTIF(device.category = 'mobile') AS mobile
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
GROUP BY 1, 2
ORDER BY 1, 2
