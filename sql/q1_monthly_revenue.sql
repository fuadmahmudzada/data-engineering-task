-- Q1: total revenue and number of orders per month (completed orders only)
SELECT TO_CHAR(order_ts, 'YYYY-MM') AS month,
       SUM(amount) AS revenue,
       COUNT(*) AS orders
FROM fact_orders
WHERE status = 'completed'
GROUP BY month
ORDER BY month;
