-- Q3: revenue and number of customers per city (customers with at least one completed order)
SELECT c.city,
       SUM(f.amount) AS revenue,
       COUNT(DISTINCT f.customer_id) AS customers
FROM fact_orders f
JOIN dim_customer c ON c.customer_id = f.customer_id
WHERE f.status = 'completed'
GROUP BY c.city
ORDER BY revenue DESC;
