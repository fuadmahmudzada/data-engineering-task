-- Q4: percent of customers with more than 1 order (completed orders, customers with at least one)
WITH per_customer AS (
    SELECT customer_id, COUNT(*) AS orders
    FROM fact_orders
    WHERE status = 'completed'
    GROUP BY customer_id
)
SELECT COUNT(*) AS customers,
       COUNT(*) FILTER (WHERE orders > 1) AS repeat_customers,
       ROUND(100.0 * COUNT(*) FILTER (WHERE orders > 1) / COUNT(*), 2) AS repeat_percent
FROM per_customer;
