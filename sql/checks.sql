-- data quality checks on the loaded tables, every bad_rows should be 0
SELECT 'quantity <= 0' AS check_name, COUNT(*) AS bad_rows
FROM fact_orders
WHERE quantity <= 0
UNION ALL
SELECT 'amount differs from quantity * unit_price', COUNT(*)
FROM fact_orders
WHERE amount <> quantity * unit_price
UNION ALL
SELECT 'status not completed, cancelled or refunded', COUNT(*)
FROM fact_orders
WHERE status NOT IN ('completed', 'cancelled', 'refunded')
UNION ALL
SELECT 'order without a known customer', COUNT(*)
FROM fact_orders f
LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
WHERE c.customer_id IS NULL
UNION ALL
SELECT 'order without a known product', COUNT(*)
FROM fact_orders f
LEFT JOIN dim_product p ON p.product_id = f.product_id
WHERE p.product_id IS NULL
UNION ALL
SELECT 'order before the customer signup date', COUNT(*)
FROM fact_orders f
JOIN dim_customer c ON c.customer_id = f.customer_id
WHERE DATE(f.order_ts) < c.signup_date;
