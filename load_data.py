import os
from datetime import datetime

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


conn = psycopg2.connect(**DB)
cur = conn.cursor()
with open("sql/schema.sql", encoding="utf-8") as f:
    cur.execute(f.read())

cust = report("customers", clean_customers(read_csv("customers.csv")))
check_unique(cust, "customer_id")
load_customers(cur, cust)

conn.commit()
cur.execute("SELECT COUNT(*) FROM dim_customer")
print("dim_customer in db:", cur.fetchone()[0])
conn.close()
