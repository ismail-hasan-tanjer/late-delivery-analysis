-- Business questions. Each query stands alone.
SET search_path = olist;

-- Q1. How often are orders late, and how much does the definition matter?
SELECT count(*)                                                        AS delivered,
       round(100.0 * avg((d.delivered_at > o.promised_date)::int), 2)  AS late_pct_by_timestamp,
       round(100.0 * avg(d.is_late::int), 2)                           AS late_pct_by_day,
       count(*) FILTER (WHERE d.delivered_at > o.promised_date AND NOT d.is_late) AS wrongly_called_late
FROM delivered_orders d JOIN orders o USING (order_id);

-- Q2. How does the late rate move from month to month?
WITH monthly AS (
    SELECT date_trunc('month', purchased_at)::date AS month, count(*) AS orders, avg(is_late::int) AS late
    FROM delivered_orders GROUP BY 1 HAVING count(*) >= 500
)
SELECT month, orders, round(100 * late, 1) AS late_pct,
       round(100 * (late - lag(late) OVER (ORDER BY month)), 1) AS change_points
FROM monthly ORDER BY month;

-- Q3. What happens to the review score as the delay grows?
SELECT CASE WHEN days_late <= -7 THEN '1. 7+ days early'
            WHEN days_late <  0  THEN '2. 1-6 days early'
            WHEN days_late =  0  THEN '3. on the promised day'
            WHEN days_late <= 3  THEN '4. 1-3 days late'
            WHEN days_late <= 7  THEN '5. 4-7 days late'
            ELSE                      '6. 8+ days late' END AS arrival,
       count(*) AS orders, round(avg(score), 2) AS mean_score,
       round(100.0 * avg((score = 1)::int), 1) AS one_star_pct
FROM delivered_orders JOIN last_review USING (order_id)
GROUP BY 1 ORDER BY 1;

-- Q4. Were late orders reviewed after they arrived, or while the customer was still waiting?
SELECT is_late, created_at::date < delivered_at::date AS surveyed_before_arrival,
       count(*) AS orders, round(avg(score), 2) AS mean_score,
       round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY is_late), 1) AS pct_of_group
FROM delivered_orders JOIN last_review USING (order_id)
GROUP BY 1, 2 ORDER BY 1, 2;

-- Q5. Who loses the time, the seller or the carrier? (median days per stage)
SELECT is_late, count(*) AS orders,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM shipped_at - purchased_at) / 86400)::numeric, 1)   AS seller_days,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM delivered_at - shipped_at) / 86400)::numeric, 1)   AS carrier_days,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY promised_day - purchased_at::date)::numeric, 1)                       AS promised_days
FROM delivered_orders
WHERE shipped_at BETWEEN purchased_at AND delivered_at     -- drops impossible timestamps
GROUP BY is_late;

-- Q6. Which states wait longest, and where is the promise broken most often?
SELECT customer_state, count(*) AS orders,
       round(100.0 * avg(is_late::int), 1) AS late_pct,
       round(avg(delivered_at::date - purchased_at::date), 1) AS mean_days,
       rank() OVER (ORDER BY avg(is_late::int) DESC) AS late_rank
FROM delivered_orders
GROUP BY customer_state HAVING count(*) >= 300
ORDER BY late_pct DESC;

-- Q7. How concentrated is the problem? Big sellers have more late orders simply because
-- they sell more, so their share of all orders is shown next to it.
WITH per_seller AS (
    SELECT seller_id, count(DISTINCT order_id) AS orders, count(DISTINCT order_id) FILTER (WHERE is_late) AS late
    FROM delivered_orders JOIN order_items USING (order_id) GROUP BY seller_id
), ranked AS (
    SELECT *, row_number() OVER (ORDER BY late DESC, seller_id) AS n,
           sum(late) OVER (ORDER BY late DESC, seller_id) AS running,
           sum(orders) OVER (ORDER BY late DESC, seller_id) AS running_orders,
           sum(late) OVER () AS total, sum(orders) OVER () AS total_orders, count(*) OVER () AS sellers
    FROM per_seller
)
SELECT n AS worst_sellers, round(100.0 * n / sellers, 1) AS pct_of_sellers,
       round(100.0 * running / total, 1) AS pct_of_late_orders,
       round(100.0 * running_orders / total_orders, 1) AS pct_of_all_orders
FROM ranked WHERE n IN (10, 50, 100, 300) ORDER BY n;

-- Q8. Do customers whose first order was late come back less often?
WITH numbered AS (
    SELECT c.customer_unique_id, d.is_late, d.purchased_at,
           row_number() OVER w AS n, lead(d.purchased_at) OVER w AS next_at
    FROM delivered_orders d JOIN customers c USING (customer_id)
    WINDOW w AS (PARTITION BY c.customer_unique_id ORDER BY d.purchased_at, d.order_id)
)
SELECT is_late AS first_order_late, count(*) AS customers,
       round(100.0 * avg(coalesce(next_at <= purchased_at + interval '180 days', false)::int), 2) AS back_in_180d_pct
FROM numbered
WHERE n = 1 AND purchased_at < timestamp '2018-03-01'      -- everyone had 180 days to return
GROUP BY is_late;