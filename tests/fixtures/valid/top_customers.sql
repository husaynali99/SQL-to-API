-- description: Top customers by spend using a CTE
-- param min_spend: float default=0.0

WITH totals AS (
    SELECT customer_id, SUM(amount_usd) AS total_spend
    FROM orders
    GROUP BY customer_id
)
SELECT customer_id, total_spend
FROM totals
WHERE total_spend >= :min_spend
ORDER BY total_spend DESC
