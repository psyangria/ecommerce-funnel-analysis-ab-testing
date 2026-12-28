-- Question: on which pages do view_item and add_to_cart fire, and with how many products attached?
-- December and January. The 60 most common page titles are named; the rest are grouped.
WITH e AS (
  SELECT
    event_name,
    PARSE_DATE('%Y%m%d', event_date) AS day,
    CONCAT(user_pseudo_id, '-', CAST((SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS STRING)) AS session_key,
    IFNULL((SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'page_title'), '(no title)') AS page_title,
    ARRAY_LENGTH(items) AS n_items,
    event_timestamp AS ts
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201201' AND '20210131'
    AND event_name IN ('view_item', 'add_to_cart', 'page_view')
),
common AS (
  SELECT page_title FROM e WHERE event_name != 'page_view' GROUP BY page_title ORDER BY COUNT(*) DESC LIMIT 60
),
ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY session_key, event_name ORDER BY ts) AS nth FROM e
)
SELECT
  r.event_name,
  DATE_TRUNC(r.day, WEEK(MONDAY)) AS week,
  IFNULL(c.page_title, '(other pages)') AS page_title,
  CASE WHEN r.n_items = 0 OR r.n_items IS NULL THEN '0' WHEN r.n_items = 1 THEN '1'
    WHEN r.n_items <= 5 THEN '2-5' ELSE '6+' END AS products_attached,
  COUNT(*) AS events,
  COUNTIF(r.nth = 1) AS first_in_session
FROM ranked AS r
LEFT JOIN common AS c ON c.page_title = r.page_title
GROUP BY 1, 2, 3, 4
ORDER BY 1, 2, 3, 4
