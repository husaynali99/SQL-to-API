-- description: Daily revenue and order count filtered by region and start date
-- endpoint: /sales/daily-revenue
-- param region: str required -- Sales region code
-- param start_date: date default=2025-01-01
-- cache_seconds: 60

SELECT
    order_date,
    region,
    COUNT(order_id) AS order_count,
    SUM(amount_usd) AS total_revenue
FROM orders
WHERE region = :region
  AND order_date >= :start_date
GROUP BY order_date, region
ORDER BY order_date DESC
