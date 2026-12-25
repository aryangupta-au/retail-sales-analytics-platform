-- Analytics queries against the warehouse schema (sql/schema.sql).
-- These mirror the Python KPI engine so an analyst can reproduce headline
-- numbers in SQL. Revenue is GST-inclusive AUD; GST component = revenue/11.
-- CASTs are used because SQLite stores exact Decimal money as TEXT.
-- GST here is total/11, while the Python engine rounds GST per line to
-- cents, so GST/ex-GST totals can differ by a few cents between the two.

-- 1. Headline KPIs: revenue, GST, orders, AOV, units
SELECT
    ROUND(SUM(net_revenue_aud), 2)                          AS revenue_inc_gst,
    ROUND(SUM(net_revenue_aud) / 11.0, 2)                   AS gst_component,
    ROUND(SUM(net_revenue_aud) * 10.0 / 11.0, 2)            AS revenue_ex_gst,
    COUNT(DISTINCT CASE WHEN returned = 0 THEN order_id END) AS orders,
    ROUND(SUM(net_revenue_aud) /
          COUNT(DISTINCT CASE WHEN returned = 0 THEN order_id END), 2)
                                                            AS average_order_value,
    SUM(CASE WHEN returned = 1 THEN -quantity ELSE quantity END) AS units_sold
FROM v_sales_net;

-- 2. Monthly revenue trend with month-on-month change (window function)
WITH monthly AS (
    SELECT strftime('%Y-%m', order_date) AS month,
           SUM(net_revenue_aud)          AS revenue,
           COUNT(DISTINCT CASE WHEN returned = 0 THEN order_id END) AS orders
    FROM v_sales_net
    GROUP BY month
)
SELECT month,
       ROUND(revenue, 2) AS revenue_aud,
       orders,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
             / LAG(revenue) OVER (ORDER BY month), 2) AS mom_change_pct
FROM monthly
ORDER BY month;

-- 3. Category performance with revenue share and gross margin
SELECT
    category,
    ROUND(SUM(net_revenue_aud), 2) AS revenue_aud,
    ROUND(100.0 * SUM(net_revenue_aud) /
          (SELECT SUM(net_revenue_aud) FROM v_sales_net), 2) AS revenue_share_pct,
    COUNT(DISTINCT CASE WHEN returned = 0 THEN order_id END) AS orders,
    ROUND(100.0 * (SUM(net_revenue_aud) * 10.0 / 11.0
          - SUM((CASE WHEN returned = 1 THEN -1 ELSE 1 END)
                * CAST(unit_cost_aud AS REAL) * quantity))
          / (SUM(net_revenue_aud) * 10.0 / 11.0), 2) AS gross_margin_pct
FROM v_sales_net
GROUP BY category
ORDER BY revenue_aud DESC;

-- 4. Store performance with conversion (orders / sessions)
SELECT
    s.store_id,
    s.store_name,
    s.state,
    ROUND(SUM(s.net_revenue_aud), 2) AS revenue_aud,
    COUNT(DISTINCT CASE WHEN s.returned = 0 THEN s.order_id END) AS orders,
    (SELECT SUM(t.sessions) FROM traffic t WHERE t.store_id = s.store_id)
        AS sessions,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN s.returned = 0 THEN s.order_id END)
          / (SELECT SUM(t.sessions) FROM traffic t WHERE t.store_id = s.store_id), 2)
        AS conversion_rate_pct
FROM v_sales_net s
GROUP BY s.store_id, s.store_name, s.state
ORDER BY revenue_aud DESC;

-- 5. Channel mix
SELECT channel,
       ROUND(SUM(net_revenue_aud), 2) AS revenue_aud,
       COUNT(DISTINCT CASE WHEN returned = 0 THEN order_id END) AS orders
FROM v_sales_net
GROUP BY channel
ORDER BY revenue_aud DESC;

-- 6. Top 10 products by revenue
SELECT product_sku, product_name, category,
       SUM(CASE WHEN returned = 1 THEN -quantity ELSE quantity END) AS units_sold,
       ROUND(SUM(net_revenue_aud), 2) AS revenue_aud
FROM v_sales_net
GROUP BY product_sku, product_name, category
ORDER BY revenue_aud DESC
LIMIT 10;

-- 7. Repeat-customer rate
WITH customer_orders AS (
    SELECT customer_id, COUNT(DISTINCT order_id) AS orders
    FROM sales WHERE returned = 0
    GROUP BY customer_id
)
SELECT COUNT(*)                                        AS customers,
       SUM(CASE WHEN orders > 1 THEN 1 ELSE 0 END)     AS repeat_customers,
       ROUND(100.0 * SUM(CASE WHEN orders > 1 THEN 1 ELSE 0 END)
             / COUNT(*), 2)                            AS repeat_rate_pct,
       ROUND(AVG(orders), 2)                           AS avg_orders_per_customer
FROM customer_orders;

-- 8. RFM base table (recency / frequency / monetary per customer)
SELECT
    customer_id,
    CAST(julianday((SELECT MAX(order_date) FROM sales))
         - julianday(MAX(order_date)) AS INTEGER) AS recency_days,
    COUNT(DISTINCT order_id)                      AS frequency_orders,
    ROUND(SUM(net_revenue_aud), 2)                AS monetary_aud
FROM v_sales_net
WHERE returned = 0
GROUP BY customer_id
ORDER BY monetary_aud DESC;

-- 9. Acquisition cohorts: customers by first-order month
WITH first_order AS (
    SELECT customer_id, strftime('%Y-%m', MIN(order_date)) AS cohort_month
    FROM sales WHERE returned = 0
    GROUP BY customer_id
)
SELECT cohort_month, COUNT(*) AS customers
FROM first_order
GROUP BY cohort_month
ORDER BY cohort_month;

-- 10. Returns and discount rates by category
SELECT
    category,
    ROUND(100.0 * SUM(CASE WHEN returned = 1 THEN net_revenue_aud * -1 ELSE 0 END)
          / SUM(CASE WHEN returned = 0
                     THEN CAST(unit_price_aud AS REAL) * quantity ELSE 0 END), 2)
        AS return_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN returned = 0 THEN CAST(discount_aud AS REAL) ELSE 0 END)
          / SUM(CASE WHEN returned = 0
                     THEN CAST(unit_price_aud AS REAL) * quantity ELSE 0 END), 2)
        AS discount_rate_pct
FROM v_sales_net
GROUP BY category
ORDER BY return_rate_pct DESC;

-- 11. Low-stock lines at the latest snapshot, with units sold
SELECT i.store_id, i.product_sku, i.product_name,
       i.units_on_hand, i.reorder_point,
       COALESCE((SELECT SUM(CASE WHEN s.returned = 1 THEN -s.quantity
                                 ELSE s.quantity END)
                 FROM sales s WHERE s.product_sku = i.product_sku), 0)
           AS units_sold_in_period
FROM inventory i
WHERE i.snapshot_date = (SELECT MAX(snapshot_date) FROM inventory)
  AND i.units_on_hand <= i.reorder_point
ORDER BY i.units_on_hand ASC;

-- 12. Inventory turnover (COGS / stock value at cost, latest snapshot)
SELECT
    ROUND((SELECT SUM((CASE WHEN returned = 1 THEN -1 ELSE 1 END)
                      * CAST(unit_cost_aud AS REAL) * quantity) FROM sales), 2)
        AS cost_of_goods_sold_aud,
    ROUND((SELECT SUM(units_on_hand * CAST(unit_cost_aud AS REAL))
           FROM inventory
           WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM inventory)), 2)
        AS stock_value_at_cost_aud;

-- 13. Ingestion data-quality summary
SELECT kind, COUNT(*) AS runs, SUM(accepted) AS accepted_rows,
       SUM(quarantined) AS quarantined_rows
FROM ingestion_runs
GROUP BY kind;

-- 14. Weekday trading pattern (0 = Sunday in SQLite strftime)
SELECT CAST(strftime('%w', order_date) AS INTEGER) AS weekday_sunday_0,
       ROUND(SUM(net_revenue_aud), 2) AS revenue_aud,
       COUNT(DISTINCT CASE WHEN returned = 0 THEN order_id END) AS orders
FROM v_sales_net
GROUP BY weekday_sunday_0
ORDER BY weekday_sunday_0;
