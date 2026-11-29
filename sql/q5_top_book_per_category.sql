-- Q5: book with the highest revenue in each category (completed orders only), ties are all shown
WITH book_revenue AS (
    SELECT p.category, p.product_id, p.title, SUM(f.amount) AS revenue
    FROM fact_orders f
    JOIN dim_product p ON p.product_id = f.product_id
    WHERE f.status = 'completed'
    GROUP BY p.category, p.product_id, p.title
),
ranked AS (
    SELECT category, product_id, title, revenue,
           RANK() OVER (PARTITION BY category ORDER BY revenue DESC) AS rnk
    FROM book_revenue
)
SELECT category, product_id, title, revenue
FROM ranked
WHERE rnk = 1
ORDER BY category;
