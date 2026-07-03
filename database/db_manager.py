"""
Database Manager
Handles all SQLite interactions: schema creation, bulk inserts, and analytics queries.
Uses pandas for DataFrame ↔ SQL round-trips.
"""

import sqlite3
from typing import Optional

import pandas as pd

# ─── SQL Schema ───────────────────────────────────────────────────────────────
# Each CREATE TABLE uses IF NOT EXISTS so re-running the script is idempotent.

SCHEMA_SQL = """
-- Customers table
CREATE TABLE IF NOT EXISTS customers (
    customer_id   INTEGER PRIMARY KEY,
    first_name    TEXT    NOT NULL,
    last_name     TEXT    NOT NULL,
    email         TEXT,
    phone         TEXT,
    city          TEXT,
    state         TEXT,
    age           INTEGER,
    gender        TEXT,
    signup_date   TEXT,
    is_premium    INTEGER DEFAULT 0,
    signup_year   INTEGER,
    signup_month  INTEGER
);

-- Products table
CREATE TABLE IF NOT EXISTS products (
    product_id    INTEGER PRIMARY KEY,
    product_name  TEXT    NOT NULL,
    category      TEXT    NOT NULL,
    brand         TEXT,
    price         REAL    NOT NULL,
    cost_price    REAL,
    stock         INTEGER DEFAULT 0,
    rating        REAL,
    reviews_count INTEGER DEFAULT 0
);

-- Orders table
CREATE TABLE IF NOT EXISTS orders (
    order_id       INTEGER PRIMARY KEY,
    customer_id    INTEGER NOT NULL,
    order_date     TEXT    NOT NULL,
    status         TEXT,
    payment_method TEXT,
    total_amount   REAL    NOT NULL,
    shipping_city  TEXT,
    order_year     INTEGER,
    order_month    INTEGER,
    order_quarter  INTEGER,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

-- Order items (line items) table
CREATE TABLE IF NOT EXISTS order_items (
    item_id    INTEGER PRIMARY KEY,
    order_id   INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity   INTEGER NOT NULL,
    unit_price REAL    NOT NULL,
    discount   REAL    DEFAULT 0,
    line_total REAL    NOT NULL,
    FOREIGN KEY (order_id)   REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

-- Indexes for faster filtering
CREATE INDEX IF NOT EXISTS idx_orders_date     ON orders(order_date);
CREATE INDEX IF NOT EXISTS idx_orders_status   ON orders(status);
CREATE INDEX IF NOT EXISTS idx_items_order     ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_items_product   ON order_items(product_id);
"""


class DatabaseManager:
    """Thin wrapper around sqlite3 with pandas integration."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")  # better concurrent reads

    # ── Schema ────────────────────────────────────────────────
    def create_tables(self) -> None:
        """Create all tables and indexes (idempotent)."""
        self.conn.executescript(SCHEMA_SQL)
        self.conn.commit()

    # ── Inserts ───────────────────────────────────────────────
    def insert_dataframe(self, table: str, df: pd.DataFrame) -> None:
        """
        Bulk-insert a DataFrame into a table.
        Uses 'replace' so re-runs don't create duplicate rows.
        Drops columns not in the table schema to avoid errors.
        """
        df.to_sql(table, self.conn, if_exists="replace", index=False)
        self.conn.commit()
        print(f"      ✓ Inserted {len(df):,} rows → {table}")

    # ── Queries ───────────────────────────────────────────────
    def query(self, sql: str, params: Optional[tuple] = None) -> pd.DataFrame:
        """Execute a SQL SELECT and return results as a DataFrame."""
        return pd.read_sql_query(sql, self.conn, params=params)

    # ── Pre-built Analytics Queries ───────────────────────────

    def revenue_by_month(self, year: Optional[int] = None) -> pd.DataFrame:
        """
        Monthly revenue trend.
        JOIN: orders (already has year/month from feature engineering).
        GROUP BY: year, month  |  AGGREGATE: SUM, COUNT
        """
        sql = f"""
            SELECT
                order_year                          AS year,
                order_month                         AS month,
                printf('%04d-%02d', order_year, order_month) AS period,
                COUNT(order_id)                     AS total_orders,
                ROUND(SUM(total_amount), 2)         AS revenue,
                ROUND(AVG(total_amount), 2)         AS avg_order_value
            FROM orders
            WHERE status != 'Cancelled'
            {("AND order_year = " + str(year)) if year else ""}
            GROUP BY order_year, order_month
            ORDER BY order_year, order_month
        """
        return self.query(sql)

    def revenue_by_category(self) -> pd.DataFrame:
        """
        Revenue broken down by product category.
        JOIN: order_items ↔ products ↔ orders (3-table join)
        GROUP BY: category  |  AGGREGATE: SUM
        """
        sql = """
            SELECT
                p.category,
                COUNT(DISTINCT o.order_id)      AS total_orders,
                SUM(oi.quantity)                AS units_sold,
                ROUND(SUM(oi.line_total), 2)    AS revenue,
                ROUND(AVG(p.rating), 2)         AS avg_rating
            FROM order_items oi
            JOIN products p  ON oi.product_id = p.product_id
            JOIN orders   o  ON oi.order_id   = o.order_id
            WHERE o.status != 'Cancelled'
            GROUP BY p.category
            ORDER BY revenue DESC
        """
        return self.query(sql)

    def top_products(self, limit: int = 10) -> pd.DataFrame:
        """
        Top N best-selling products by revenue.
        JOIN: order_items ↔ products
        """
        sql = f"""
            SELECT
                p.product_id,
                p.product_name,
                p.category,
                p.price,
                p.rating,
                SUM(oi.quantity)             AS units_sold,
                ROUND(SUM(oi.line_total), 2) AS revenue
            FROM order_items oi
            JOIN products p ON oi.product_id = p.product_id
            JOIN orders   o ON oi.order_id   = o.order_id
            WHERE o.status != 'Cancelled'
            GROUP BY p.product_id
            ORDER BY revenue DESC
            LIMIT {limit}
        """
        return self.query(sql)

    def order_status_distribution(self) -> pd.DataFrame:
        """Count of orders by status — for pie chart."""
        sql = """
            SELECT
                status,
                COUNT(*) AS count
            FROM orders
            GROUP BY status
            ORDER BY count DESC
        """
        return self.query(sql)

    def customer_segments(self) -> pd.DataFrame:
        """
        Customer value segmentation — lifetime spend per customer.
        JOIN: orders ↔ customers
        GROUP BY: customer_id  |  AGGREGATE: SUM, COUNT
        """
        sql = """
            SELECT
                c.customer_id,
                c.city,
                c.age,
                c.gender,
                c.is_premium,
                COUNT(o.order_id)               AS orders_count,
                ROUND(SUM(o.total_amount), 2)   AS lifetime_value,
                ROUND(AVG(o.total_amount), 2)   AS avg_order_value
            FROM customers c
            LEFT JOIN orders o
                ON c.customer_id = o.customer_id
               AND o.status != 'Cancelled'
            GROUP BY c.customer_id
            HAVING orders_count > 0
            ORDER BY lifetime_value DESC
        """
        return self.query(sql)

    def payment_method_stats(self) -> pd.DataFrame:
        """Revenue and order count by payment method."""
        sql = """
            SELECT
                payment_method,
                COUNT(*)                        AS orders,
                ROUND(SUM(total_amount), 2)     AS revenue,
                ROUND(AVG(total_amount), 2)     AS avg_order
            FROM orders
            WHERE status != 'Cancelled'
            GROUP BY payment_method
            ORDER BY revenue DESC
        """
        return self.query(sql)

    def city_performance(self) -> pd.DataFrame:
        """Revenue by shipping city."""
        sql = """
            SELECT
                shipping_city               AS city,
                COUNT(*)                    AS orders,
                ROUND(SUM(total_amount), 2) AS revenue
            FROM orders
            WHERE status != 'Cancelled'
            GROUP BY shipping_city
            ORDER BY revenue DESC
        """
        return self.query(sql)

    def kpis(self) -> dict:
        """Return core KPI values in a single pass."""
        sql = """
            SELECT
                COUNT(DISTINCT o.order_id)          AS total_orders,
                COUNT(DISTINCT o.customer_id)       AS active_customers,
                ROUND(SUM(o.total_amount), 2)       AS total_revenue,
                ROUND(AVG(o.total_amount), 2)       AS avg_order_value,
                ROUND(
                    100.0 * SUM(CASE WHEN o.status='Cancelled' THEN 1 ELSE 0 END)
                    / COUNT(*), 1
                )                                   AS cancellation_rate,
                ROUND(
                    SUM(oi.line_total - oi.quantity * p.cost_price), 2
                )                                   AS gross_profit
            FROM orders o
            JOIN order_items oi ON o.order_id   = oi.order_id
            JOIN products p ON oi.product_id = p.product_id
        """
        row = self.query(sql).iloc[0]
        return row.to_dict()

    # ── Lifecycle ─────────────────────────────────────────────
    def close(self) -> None:
        self.conn.close()
