-- Q2: top 5 books by revenue (completed orders only)
SELECT p.product_id,
       p.title,
       p.category,
       SUM(f.amount) AS revenue
FROM fact_orders f
JOIN dim_product p ON p.product_id = f.product_id
WHERE f.status = 'completed'
GROUP BY p.product_id, p.title, p.category
ORDER BY revenue DESC, p.product_id
LIMIT 5;
