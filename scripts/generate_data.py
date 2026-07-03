"""
E-commerce Data Generator
Generates realistic dummy data for customers, products, and orders.
Uses Faker for realistic names/addresses and NumPy for statistical distributions.
"""

import os
import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from faker import Faker

# Initialize Faker for realistic data
fake = Faker("en_US")
Faker.seed(42)
np.random.seed(42)
random.seed(42)

# ─── Configuration ────────────────────────────────────────────────────────────
NUM_CUSTOMERS = 1000
NUM_PRODUCTS = 120
NUM_ORDERS = 6000

# Product categories with weight distribution
CATEGORIES = {
    "Electronics": 0.25,
    "Clothing": 0.20,
    "Home & Garden": 0.15,
    "Sports": 0.12,
    "Beauty": 0.10,
    "Books": 0.08,
    "Toys": 0.06,
    "Food & Grocery": 0.04,
}

# Order statuses with realistic distribution
ORDER_STATUSES = {
    "Delivered": 0.55,
    "Shipped": 0.20,
    "Processing": 0.12,
    "Cancelled": 0.08,
    "Returned": 0.05,
}

# Payment methods
PAYMENT_METHODS = [
    "Credit Card",
    "Debit Card",
    "PayPal",
    "UPI",
    "Net Banking",
    "Cash on Delivery",
]

# Cities for shipping
CITIES = [
    "New York",
    "Los Angeles",
    "Chicago",
    "Houston",
    "Phoenix",
    "Philadelphia",
    "San Antonio",
    "San Diego",
    "Dallas",
    "San Jose",
    "Austin",
    "Jacksonville",
    "Fort Worth",
    "Columbus",
    "Charlotte",
]


def weighted_choice(options: dict) -> str:
    """Return a random key from a dict using values as weights."""
    keys = list(options.keys())
    weights = list(options.values())
    return random.choices(keys, weights=weights, k=1)[0]


# ─── Generator Functions ──────────────────────────────────────────────────────


def generate_customers(n: int = NUM_CUSTOMERS) -> pd.DataFrame:
    """
    Generate realistic customer records.
    Includes deliberate nulls and duplicates for cleaning demonstration.
    """
    records = []
    for i in range(1, n + 1):
        # Introduce ~3% null emails to demonstrate cleaning
        email = fake.email() if random.random() > 0.03 else None
        # Introduce ~2% null phone numbers
        phone = fake.phone_number() if random.random() > 0.02 else None

        records.append(
            {
                "customer_id": i,
                "first_name": fake.first_name(),
                "last_name": fake.last_name(),
                "email": email,
                "phone": phone,
                "city": random.choice(CITIES),
                "state": fake.state_abbr(),
                "age": int(np.random.normal(35, 12)),  # age ~ N(35, 12)
                "gender": random.choice(["Male", "Female", "Other"]),
                "signup_date": fake.date_between(
                    start_date="-3y", end_date="today"
                ).strftime("%Y-%m-%d"),
                "is_premium": int(random.random() < 0.25),  # 25% premium
            }
        )

    df = pd.DataFrame(records)

    # Inject 20 intentional duplicates for cleaning demo
    dupes = df.sample(20, random_state=1).copy()
    df = pd.concat([df, dupes], ignore_index=True)

    return df


def generate_products(n: int = NUM_PRODUCTS) -> pd.DataFrame:
    """
    Generate a realistic product catalogue with pricing and stock levels.
    Prices follow a log-normal distribution so a few items are expensive.
    """
    category_keys = list(CATEGORIES.keys())
    category_wts = list(CATEGORIES.values())

    records = []
    for i in range(1, n + 1):
        category = random.choices(category_keys, weights=category_wts, k=1)[0]
        base_price = np.random.lognormal(mean=3.5, sigma=1.0)  # log-normal pricing
        base_price = round(max(4.99, min(base_price, 1499.99)), 2)
        cost_price = round(base_price * random.uniform(0.4, 0.65), 2)

        records.append(
            {
                "product_id": i,
                "product_name": fake.bs().title()[:60],
                "category": category,
                "brand": fake.company()[:40],
                "price": base_price,
                "cost_price": cost_price,
                "stock": int(
                    np.random.exponential(scale=80)
                ),  # some items out-of-stock
                "rating": round(random.uniform(2.5, 5.0), 1),
                "reviews_count": int(np.random.exponential(scale=200)),
            }
        )

    return pd.DataFrame(records)


def generate_orders(
    customers: pd.DataFrame,
    products: pd.DataFrame,
    n: int = NUM_ORDERS,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Generate orders and order-line items.
    Returns (orders_df, order_items_df).
    Premium customers tend to order more frequently and spend more.
    """
    customer_ids = customers["customer_id"].tolist()
    product_ids = products["product_id"].tolist()

    # Give premium customers 3× higher selection probability
    premium_mask = customers["is_premium"].astype(bool)
    weights = np.where(premium_mask, 3.0, 1.0)
    weights = weights / weights.sum()

    orders, items = [], []
    item_id = 1
    start_date = datetime.now() - timedelta(days=365 * 2)

    for order_id in range(1, n + 1):
        cust_id = int(np.random.choice(customer_ids, p=weights))
        order_date = start_date + timedelta(
            seconds=random.randint(
                0, int((datetime.now() - start_date).total_seconds())
            )
        )
        status = weighted_choice(ORDER_STATUSES)
        payment_method = random.choice(PAYMENT_METHODS)
        num_items = int(np.random.geometric(p=0.55))  # geometric: usually 1–3 items
        num_items = max(1, min(num_items, 8))

        selected_products = random.choices(product_ids, k=num_items)
        order_total = 0.0

        for pid in selected_products:
            product = products[products["product_id"] == pid].iloc[0]
            qty = random.randint(1, 5)
            price = float(product["price"])
            # Occasional discount (30% chance)
            discount = (
                round(random.uniform(0.05, 0.30), 2) if random.random() < 0.30 else 0.0
            )
            line_total = round(price * qty * (1 - discount), 2)
            order_total += line_total

            items.append(
                {
                    "item_id": item_id,
                    "order_id": order_id,
                    "product_id": pid,
                    "quantity": qty,
                    "unit_price": price,
                    "discount": discount,
                    "line_total": line_total,
                }
            )
            item_id += 1

        orders.append(
            {
                "order_id": order_id,
                "customer_id": cust_id,
                "order_date": order_date.strftime("%Y-%m-%d"),
                "status": status,
                "payment_method": payment_method,
                "total_amount": round(order_total, 2),
                "shipping_city": random.choice(CITIES),
            }
        )

    return pd.DataFrame(orders), pd.DataFrame(items)


# ─── Data Cleaning & Transformation ──────────────────────────────────────────


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean customer data:
    - Remove duplicates
    - Fill null emails with a placeholder
    - Fill null phones with 'N/A'
    - Clamp age to realistic range [18, 90]
    - Standardise column names (already snake_case)
    - Derive a signup_year feature
    """
    print(f"  [clean_customers] Raw rows: {len(df)}, nulls: {df.isnull().sum().sum()}")

    # Remove duplicate rows
    df = df.drop_duplicates()

    # Handle null values
    df["email"] = df["email"].fillna("unknown@placeholder.com")
    df["phone"] = df["phone"].fillna("N/A")

    # Filter invalid ages
    df = df[(df["age"] >= 18) & (df["age"] <= 90)]

    # Convert date column and add feature-engineered columns
    df["signup_date"] = pd.to_datetime(df["signup_date"])
    df["signup_year"] = df["signup_date"].dt.year
    df["signup_month"] = df["signup_date"].dt.month

    print(f"  [clean_customers] Clean rows: {len(df)}")
    return df


def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean orders:
    - Parse order_date to datetime
    - Add year/month/quarter columns for time-series analysis
    - Remove records with non-positive totals
    """
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["order_year"] = df["order_date"].dt.year
    df["order_month"] = df["order_date"].dt.month
    df["order_quarter"] = df["order_date"].dt.quarter

    # Remove invalid orders (negative or zero total)
    df = df[df["total_amount"] > 0]

    return df


# ─── Entry Point ─────────────────────────────────────────────────────────────


def main(db_path: str) -> None:
    """Generate, clean, and load all data into the SQLite database."""
    from database.db_manager import DatabaseManager

    print("=" * 55)
    print("  E-commerce Data Generator")
    print("=" * 55)

    # ── Step 1: Generate raw data ──────────────────────────────
    print("\n[1/4] Generating raw data…")
    customers_raw = generate_customers()
    products = generate_products()
    orders_raw, order_items = generate_orders(customers_raw, products)
    print(f"      Customers : {len(customers_raw):,}")
    print(f"      Products  : {len(products):,}")
    print(f"      Orders    : {len(orders_raw):,}")
    print(f"      Line items: {len(order_items):,}")

    # ── Step 2: Clean & transform ──────────────────────────────
    print("\n[2/4] Cleaning & transforming…")
    customers = clean_customers(customers_raw)
    orders = clean_orders(orders_raw)

    # ── Step 3: Load to SQLite ─────────────────────────────────
    print("\n[3/4] Loading into SQLite…")
    db = DatabaseManager(db_path)
    db.create_tables()
    db.insert_dataframe("customers", customers)
    db.insert_dataframe("products", products)
    db.insert_dataframe("orders", orders)
    db.insert_dataframe("order_items", order_items)

    # ── Step 4: Verify ─────────────────────────────────────────
    print("\n[4/4] Verification…")
    for table in ["customers", "products", "orders", "order_items"]:
        count = db.query(f"SELECT COUNT(*) AS n FROM {table}").iloc[0]["n"]
        print(f"      {table:<15}: {count:,} rows")

    db.close()
    print("\n  Done! Database ready at:", db_path)
    print("=" * 55)


if __name__ == "__main__":
    # Run from the streamlit-app root: python -m scripts.generate_data
    db_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "data", "ecommerce.db"
    )
    needs_seed = not os.path.exists(db_path)

    if needs_seed:
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
    main(db_path)
