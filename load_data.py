import os
import sys
from datetime import datetime
from decimal import Decimal

import pandas as pd
import psycopg2

DB = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": os.environ.get("DB_PORT", "5432"),
    "user": os.environ.get("DB_USER", "postgres"),
    "password": os.environ.get("DB_PASSWORD", "postgres"),
    "dbname": os.environ.get("DB_NAME", "bookstore"),
}

CITY = {
    "Bakı": "Bakı", "Baki": "Bakı", "BAKU": "Bakı", "baku": "Bakı",
    "Sumqayıt": "Sumqayıt", "Sumqayit": "Sumqayıt", "SUMGAIT": "Sumqayıt",
    "Gəncə": "Gəncə", "Gence": "Gəncə", "GANJA": "Gəncə",
    "Şəki": "Şəki", "Sheki": "Şəki",
    "Lənkəran": "Lənkəran", "Lenkeran": "Lənkəran",
}

# IT is treated as Texnologiya (my call, it only ever appears as "IT")
CATEGORY = {
    "Biznes": "Biznes", "biznes": "Biznes",
    "Tarix": "Tarix", "TARIX": "Tarix",
    "Uşaq kitabları": "Uşaq kitabları", "usaq kitablari": "Uşaq kitabları",
    "Texnologiya": "Texnologiya", "texnologiya": "Texnologiya", "IT": "Texnologiya",
    "bədii ədəbiyyat": "Bədii ədəbiyyat", "BƏDİİ": "Bədii ədəbiyyat",
}


def read_csv(name):
    return pd.read_csv("data/" + name, dtype=str, keep_default_na=False, encoding="utf-8")


def mark(df, mask, reason):
    mask = mask & (df["reason"] == "")
    df.loc[mask, "reason"] = reason


def parse_date(s):
    if "/" in s:
        return datetime.strptime(s, "%d/%m/%Y").date()
    if "." in s:
        return datetime.strptime(s, "%d.%m.%Y").date()
    return datetime.strptime(s, "%Y-%m-%d").date()


def parse_ts(s):
    if "T" in s:
        return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S")
    if "." in s:
        return datetime.strptime(s, "%d.%m.%Y %H:%M")
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")


def none_if_blank(s):
    if s == "":
        return None
    return s


def clean_customers(df):
    df = df.copy()
    df["reason"] = ""
    # the all caps name is the bad copy of a duplicated id, so it goes last and gets dropped
    df["caps"] = df["full_name"] == df["full_name"].str.upper()
    df = df.sort_values("caps", kind="stable")
    mark(df, df["customer_id"].duplicated(), "duplicate customer_id")
    df["city"] = [CITY[c.strip()] for c in df["city"]]
    df["signup_date"] = [parse_date(s) for s in df["signup_date"]]
    return df.drop(columns="caps")


def clean_price(s):
    return s.replace("AZN", "").replace(",", ".").strip()


def clean_products(df):
    df = df.copy()
    df["reason"] = ""
    df["category"] = [CATEGORY[c.strip()] for c in df["category"]]
    df["price"] = [clean_price(p) for p in df["price"]]
    return df


def clean_orders(df, product_ids):
    df = df.copy()
    df["reason"] = ""
    mark(df, df["order_id"].duplicated(), "duplicate order_id")
    mark(df, df["quantity"].astype(int) <= 0, "quantity <= 0")
    mark(df, ~df["product_id"].isin(product_ids), "unknown product")
    mark(df, df["customer_id"] == "", "blank customer_id")
    df["order_ts"] = [parse_ts(s) for s in df["order_ts"]]
    df["status"] = df["status"].str.lower()
    return df


def report(name, df):
    dropped = df[df["reason"] != ""]
    loaded = df[df["reason"] == ""]
    print(f"{name}: read {len(df)}, dropped {len(dropped)}, loaded {len(loaded)}")
    for reason, n in dropped["reason"].value_counts().items():
        print(f"  dropped {n}: {reason}")
    os.makedirs("rejected", exist_ok=True)
    dropped.to_csv(f"rejected/{name}.csv", index=False, encoding="utf-8")
    return loaded


def check_unique(df, col):
    if not df[col].is_unique:
        raise SystemExit(f"{col} is not unique after cleaning")
    print(f"  {col} unique: yes")


def load_customers(cur, df):
    rows = []
    for r in df.itertuples(index=False):
        rows.append((r.customer_id, r.full_name, r.city, r.signup_date, none_if_blank(r.email)))
    # upsert: same key again overwrites the row, so a rerun does not duplicate anything
    cur.executemany(
        """INSERT INTO dim_customer (customer_id, full_name, city, signup_date, email)
           VALUES (%s, %s, %s, %s, %s)
           ON CONFLICT (customer_id) DO UPDATE SET
               full_name = EXCLUDED.full_name,
               city = EXCLUDED.city,
               signup_date = EXCLUDED.signup_date,
               email = EXCLUDED.email""",
        rows,
    )


def load_products(cur, df):
    rows = []
    for r in df.itertuples(index=False):
        rows.append((r.product_id, r.title, r.category, none_if_blank(r.price)))
    cur.executemany(
        """INSERT INTO dim_product (product_id, title, category, price)
           VALUES (%s, %s, %s, %s)
           ON CONFLICT (product_id) DO UPDATE SET
               title = EXCLUDED.title,
               category = EXCLUDED.category,
               price = EXCLUDED.price""",
        rows,
    )


def load_orders(cur, df):
    rows = []
    for r in df.itertuples(index=False):
        qty = int(r.quantity)
        price = Decimal(r.unit_price)
        rows.append((r.order_id, r.order_ts, r.customer_id, r.product_id, qty, price, qty * price, r.status))
    cur.executemany(
        """INSERT INTO fact_orders
               (order_id, order_ts, customer_id, product_id, quantity, unit_price, amount, status)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT (order_id) DO UPDATE SET
               order_ts = EXCLUDED.order_ts,
               customer_id = EXCLUDED.customer_id,
               product_id = EXCLUDED.product_id,
               quantity = EXCLUDED.quantity,
               unit_price = EXCLUDED.unit_price,
               amount = EXCLUDED.amount,
               status = EXCLUDED.status""",
        rows,
    )


def count_changes(cur, df):
    # look at what is already in the db before the upsert overwrites it
    cur.execute("SELECT order_id, status FROM fact_orders")
    before = dict(cur.fetchall())
    new = 0
    changed = 0
    same = 0
    for r in df.itertuples(index=False):
        if r.order_id not in before:
            new += 1
        elif before[r.order_id] != r.status:
            changed += 1
        else:
            same += 1
    print(f"  new {new}, status changed {changed}, unchanged {same}")
    return len(before), new


def check_count(cur, table, expected, what="loaded"):
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    n = cur.fetchone()[0]
    # more rows in db than loaded means rows from an older run are still there (upsert never deletes)
    if n == expected:
        print(f"  {table}: {n} rows in db, same as {what}, ok")
        return True
    print(f"  {table}: {n} rows in db but {what} {expected}, MISMATCH")
    return False


def check_revenue(cur):
    # revenue = completed orders only, cancelled and refunded are left out
    cur.execute("SELECT SUM(amount) FROM fact_orders WHERE status = 'completed'")
    total = cur.fetchone()[0]
    cur.execute(
        """SELECT SUM(month_revenue) FROM (
               SELECT SUM(amount) AS month_revenue
               FROM fact_orders
               WHERE status = 'completed'
               GROUP BY DATE_TRUNC('month', order_ts)
           ) m"""
    )
    monthly = cur.fetchone()[0]
    if total == monthly:
        print(f"  revenue: total {total}, sum of months {monthly}, ok")
        return True
    print(f"  revenue: total {total}, sum of months {monthly}, MISMATCH")
    return False


def run_checks(cur):
    with open("sql/checks.sql", encoding="utf-8") as f:
        cur.execute(f.read())
    failed = 0
    for name, bad_rows in cur.fetchall():
        if bad_rows == 0:
            print(f"  {name}: 0, ok")
        else:
            print(f"  {name}: {bad_rows}, FAIL")
            failed += 1
    return failed


conn = psycopg2.connect(**DB)
cur = conn.cursor()
with open("sql/schema.sql", encoding="utf-8") as f:
    cur.execute(f.read())

cust = report("customers", clean_customers(read_csv("customers.csv")))
check_unique(cust, "customer_id")
load_customers(cur, cust)

prod = report("products", clean_products(read_csv("products.csv")))
check_unique(prod, "product_id")
load_products(cur, prod)

orders_file = "orders_2026_08_10.csv"
label = "orders"
if len(sys.argv) > 1:
    orders_file = sys.argv[1]
    label = orders_file.replace(".csv", "")

orders = clean_orders(read_csv(orders_file), set(prod["product_id"]))
orders = report(label, orders)
check_unique(orders, "order_id")
before, new = count_changes(cur, orders)
load_orders(cur, orders)

conn.commit()
print("checks after load")
results = []
results.append(check_count(cur, "dim_customer", len(cust)))
results.append(check_count(cur, "dim_product", len(prod)))
if len(sys.argv) > 1:
    results.append(check_count(cur, "fact_orders", before + new, "before + new"))
else:
    results.append(check_count(cur, "fact_orders", len(orders)))
results.append(check_revenue(cur))
failed = results.count(False)

print("data quality checks")
failed += run_checks(cur)
conn.close()
if failed > 0:
    raise SystemExit(f"{failed} check(s) failed")
