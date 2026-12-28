-- Question: do visitors come back?
-- Week N = days 7N to 7N+6 after a user's own first day. A cohort-week cell appears only if every
-- user in the cohort could be observed for that whole week, so partial weeks never drag it down.
-- population 'all_first_seen': everyone, dated by first appearance in the data. In early November
--   this mislabels existing customers as new, because the data starts on 1 Nov 2020.
-- population 'confirmed_new': only users with a first_visit event on their first day.
WITH activity AS (
  SELECT
    user_pseudo_id,
    PARSE_DATE('%Y%m%d', event_date) AS day,
    MAX(IF(event_name = 'first_visit', 1, 0)) AS had_first_visit
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131' AND user_pseudo_id IS NOT NULL
  GROUP BY user_pseudo_id, day
),
firsts AS (
  SELECT
    user_pseudo_id,
    day AS first_day,
    had_first_visit
  FROM activity
  WHERE TRUE
  QUALIFY ROW_NUMBER() OVER (PARTITION BY user_pseudo_id ORDER BY day) = 1
),
users AS (
  SELECT 'all_first_seen' AS population, user_pseudo_id, first_day FROM firsts
  UNION ALL
  SELECT 'confirmed_new', user_pseudo_id, first_day FROM firsts WHERE had_first_visit = 1
),
cohorts AS (
  -- The data starts on a Sunday, so Sunday weeks make every cohort a full seven days.
  SELECT *, DATE_TRUNC(first_day, WEEK(SUNDAY)) AS cohort_week FROM users
),
sizes AS (
  SELECT population, cohort_week, COUNT(*) AS cohort_users FROM cohorts GROUP BY population, cohort_week
),
weeks AS (
  SELECT week_n FROM UNNEST(GENERATE_ARRAY(1, 12)) AS week_n
),
returned AS (
  SELECT
    c.population,
    c.cohort_week,
    DIV(DATE_DIFF(a.day, c.first_day, DAY), 7) AS week_n,
    COUNT(DISTINCT c.user_pseudo_id) AS active_users
  FROM cohorts AS c
  JOIN activity AS a ON a.user_pseudo_id = c.user_pseudo_id
  GROUP BY population, cohort_week, week_n
)
SELECT
  s.population,
  s.cohort_week,
  w.week_n,
  s.cohort_users,
  IFNULL(r.active_users, 0) AS active_users
FROM sizes AS s
CROSS JOIN weeks AS w
LEFT JOIN returned AS r
  ON r.population = s.population AND r.cohort_week = s.cohort_week AND r.week_n = w.week_n
-- last day the cohort's newest user needs: cohort_week + 6, then the end of their week N
WHERE DATE_ADD(s.cohort_week, INTERVAL (6 + 7 * w.week_n + 6) DAY) <= DATE '2021-01-31'
ORDER BY population, cohort_week, week_n
