-- Question: how many different users would each test get, and what are their baselines?
-- Entrants: users whose first product view (or cart) in the period falls in three full weeks,
-- 4-24 January. Everyone is followed for exactly 7 days, so late entrants are not undercounted.
-- The data ends on 31 January, which is why entry stops on the 24th.
WITH ev AS (
  SELECT user_pseudo_id, event_name, event_timestamp AS ts, event_date
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20210104' AND '20210131'
    AND event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
    AND user_pseudo_id IS NOT NULL
),
entries AS (
  SELECT IF(event_name = 'view_item', 'product page', 'cart') AS test, user_pseudo_id, MIN(ts) AS entry_ts
  FROM ev
  WHERE event_name IN ('view_item', 'add_to_cart') AND event_date <= '20210124'
  GROUP BY 1, 2
),
outcomes AS (
  SELECT
    n.test,
    n.user_pseudo_id,
    MAX(IF(e.event_name = 'add_to_cart', 1, 0)) AS carted,
    MAX(IF(e.event_name = 'begin_checkout', 1, 0)) AS checked_out,
    MAX(IF(e.event_name = 'purchase', 1, 0)) AS purchased
  FROM entries AS n
  JOIN ev AS e
    ON e.user_pseudo_id = n.user_pseudo_id
    AND e.ts >= n.entry_ts
    AND e.ts < n.entry_ts + 604800000000  -- 7 days in microseconds
  GROUP BY 1, 2
)
SELECT test, COUNT(*) AS users, SUM(carted) AS carted, SUM(checked_out) AS checked_out, SUM(purchased) AS purchased
FROM outcomes
GROUP BY 1
ORDER BY 1
