SET search_path = olist;

-- One row per delivered order, with lateness defined once for the whole project.
-- promised_date is midnight, so "delivered_at > promised_date" would call an order
-- late when it arrives on the promised day itself. Compare dates, not timestamps.
CREATE OR REPLACE VIEW delivered_orders AS
SELECT o.order_id,
       o.customer_id,
       c.state                                         AS customer_state,
       c.zip_prefix                                    AS customer_zip,
       o.purchased_at,
       o.shipped_at,
       o.delivered_at,
       o.promised_date::date                           AS promised_day,
       o.delivered_at::date - o.promised_date::date    AS days_late,
       o.delivered_at::date > o.promised_date::date    AS is_late
FROM orders o
JOIN customers c USING (customer_id)
WHERE o.status = 'delivered'
  AND o.delivered_at IS NOT NULL;

-- 547 orders have more than one review. Keep the last answer.
CREATE OR REPLACE VIEW last_review AS
SELECT DISTINCT ON (order_id) order_id, score, created_at, answered_at
FROM reviews
ORDER BY order_id, answered_at DESC, review_id;

-- One point per zip prefix. Some source points lie outside Brazil, so they are dropped first.
DROP MATERIALIZED VIEW IF EXISTS zip_point;
CREATE MATERIALIZED VIEW zip_point AS
SELECT zip_prefix,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY lat) AS lat,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY lng) AS lng
FROM geolocation
WHERE lat BETWEEN -33.8 AND 5.3 AND lng BETWEEN -74.0 AND -34.7
GROUP BY zip_prefix;
CREATE UNIQUE INDEX zip_point_key ON zip_point (zip_prefix);