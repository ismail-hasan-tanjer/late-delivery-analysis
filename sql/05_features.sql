-- One row per delivered order, using only what was known at the moment of purchase.
-- shipped_at, delivered_at and reviews are never used as inputs.
SET search_path = olist;
DROP TABLE IF EXISTS features;

CREATE TABLE features AS
WITH item_totals AS (
    SELECT i.order_id,
           count(*)                                    AS items,
           count(DISTINCT i.seller_id)                 AS sellers,
           sum(i.price)                                AS price,
           sum(i.freight)                              AS freight,
           sum(p.weight_g)                             AS weight_g,
           sum(p.length_cm * p.height_cm * p.width_cm) AS volume_cm3
    FROM order_items i JOIN products p USING (product_id)
    GROUP BY i.order_id
),
main_item AS (      -- the dearest item stands for the order
    SELECT DISTINCT ON (i.order_id)
           i.order_id, i.seller_id, s.state AS seller_state, s.zip_prefix AS seller_zip,
           coalesce(t.category_english, p.category, 'unknown') AS category
    FROM order_items i
    JOIN products p USING (product_id)
    JOIN sellers s USING (seller_id)
    LEFT JOIN category_translation t USING (category)
    ORDER BY i.order_id, i.price DESC, i.item_no
),
base AS (
    SELECT d.order_id, d.purchased_at, d.is_late, d.customer_state, m.seller_id, m.seller_state, m.category,
           d.promised_day - d.purchased_at::date AS promised_days,
           t.items, t.sellers, t.price, t.freight, t.weight_g, t.volume_cm3,
           -- the day the outcome became known: on arrival, or once the promise was broken
           LEAST(d.delivered_at, (d.promised_day + 1)::timestamp) AS known_at,
           2 * 6371 * asin(sqrt(
               power(sin(radians(cz.lat - sz.lat) / 2), 2)
               + cos(radians(sz.lat)) * cos(radians(cz.lat)) * power(sin(radians(cz.lng - sz.lng) / 2), 2)
           )) AS distance_km
    FROM delivered_orders d
    JOIN item_totals t USING (order_id)
    JOIN main_item m USING (order_id)
    LEFT JOIN zip_point cz ON cz.zip_prefix = d.customer_zip
    LEFT JOIN zip_point sz ON sz.zip_prefix = m.seller_zip
),
-- Two kinds of event on one timeline: an outcome becoming known, and a purchase asking
-- "what was known so far?". The purchase is placed a microsecond early, so an outcome
-- recorded at the same instant is never counted.
events AS (
    SELECT known_at AS at, NULL AS order_id, seller_id, customer_state, 1 AS known, is_late::int AS late FROM base
    UNION ALL
    SELECT purchased_at - interval '1 microsecond', order_id, seller_id, customer_state, 0, 0 FROM base
),
history AS (
    SELECT order_id,
           sum(known) OVER seller                            AS seller_known,
           sum(late)  OVER seller                            AS seller_late,
           sum(known) OVER recent_state                      AS state_known_30d,
           sum(late)  OVER recent_state                      AS state_late_30d,
           sum(known) OVER recent_all                        AS all_known_14d,
           sum(late)  OVER recent_all                        AS all_late_14d
    FROM events
    WINDOW seller       AS (PARTITION BY seller_id ORDER BY at),
           recent_state AS (PARTITION BY customer_state ORDER BY at
                            RANGE BETWEEN '30 days' PRECEDING AND CURRENT ROW),
           recent_all   AS (ORDER BY at
                            RANGE BETWEEN '14 days' PRECEDING AND CURRENT ROW)
)
SELECT b.order_id, b.purchased_at, b.known_at, b.is_late,
       b.promised_days, b.items, b.sellers, b.price, b.freight, b.weight_g, b.volume_cm3, b.distance_km,
       extract(isodow FROM b.purchased_at)::int AS weekday,
       extract(hour   FROM b.purchased_at)::int AS hour,
       b.customer_state, b.seller_state, b.category,
       h.seller_known,
       h.seller_late::float     / NULLIF(h.seller_known, 0)    AS seller_late_rate,
       h.state_late_30d::float  / NULLIF(h.state_known_30d, 0) AS state_late_rate_30d,
       h.all_late_14d::float    / NULLIF(h.all_known_14d, 0)   AS all_late_rate_14d
FROM base b
JOIN history h USING (order_id);

ALTER TABLE features ADD PRIMARY KEY (order_id);