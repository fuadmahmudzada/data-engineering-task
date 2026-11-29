CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id TEXT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    city        TEXT NOT NULL,
    signup_date DATE NOT NULL,
    email       TEXT
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_id TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    category   TEXT NOT NULL,
    price      NUMERIC(10, 2)
);

-- one row per order. amount = quantity * unit_price, filled by load_data.py
CREATE TABLE IF NOT EXISTS fact_orders (
    order_id    TEXT PRIMARY KEY,
    order_ts    TIMESTAMP NOT NULL,
    customer_id TEXT NOT NULL REFERENCES dim_customer (customer_id),
    product_id  TEXT NOT NULL REFERENCES dim_product (product_id),
    quantity    INTEGER NOT NULL,
    unit_price  NUMERIC(10, 2) NOT NULL,
    amount      NUMERIC(12, 2) NOT NULL,
    status      TEXT NOT NULL
);
