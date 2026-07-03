"""
E-commerce Sales Analytics Dashboard
=====================================
Run with:  streamlit run app.py

Structure
---------
  app.py                  ← this file (Streamlit entry point)
  database/db_manager.py  ← SQLite queries & schema
  scripts/generate_data.py← synthetic data generator
  data/ecommerce.db       ← auto-created SQLite database
"""

import os
import sys

# ── Make sure local modules are importable ────────────────────────────────────
sys.path.insert(0, os.path.dirname(__file__))

import matplotlib
import pandas as pd
import streamlit as st

matplotlib.use("Agg")  # non-interactive backend for server environments
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

from database.db_manager import DatabaseManager

# ── Constants ──────────────────────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "ecommerce.db")
PAGE_TITLE = "E-commerce Analytics"

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title=PAGE_TITLE,
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ── Database bootstrap (auto-generate if missing) ──────────────────────────────
@st.cache_resource(show_spinner="Setting up database…")
def get_db() -> DatabaseManager:
    """
    Return a shared DatabaseManager.
    If the database doesn't exist yet, generate and load data automatically.
    """
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    needs_seed = not os.path.exists(DB_PATH)

    db = DatabaseManager(DB_PATH)
    db.create_tables()

    if needs_seed:
        # Import the generator and run it inline
        from scripts.generate_data import (
            clean_customers,
            clean_orders,
            generate_customers,
            generate_orders,
            generate_products,
        )

        with st.spinner("Generating sample data (first run only — takes ~10 s)…"):
            customers_raw = generate_customers()
            products = generate_products()
            orders_raw, order_items = generate_orders(customers_raw, products)
            customers = clean_customers(customers_raw)
            orders = clean_orders(orders_raw)

            db.insert_dataframe("customers", customers)
            db.insert_dataframe("products", products)
            db.insert_dataframe("orders", orders)
            db.insert_dataframe("order_items", order_items)

    return db


# ── Cached data loaders ────────────────────────────────────────────────────────
@st.cache_data(ttl=300, show_spinner=False)
def load_revenue_by_month(_db: DatabaseManager, year: int | None) -> pd.DataFrame:
    return _db.revenue_by_month(year)


@st.cache_data(ttl=300, show_spinner=False)
def load_category(_db: DatabaseManager) -> pd.DataFrame:
    return _db.revenue_by_category()


@st.cache_data(ttl=300, show_spinner=False)
def load_top_products(_db: DatabaseManager, limit: int) -> pd.DataFrame:
    return _db.top_products(limit)


@st.cache_data(ttl=300, show_spinner=False)
def load_status(_db: DatabaseManager) -> pd.DataFrame:
    return _db.order_status_distribution()


@st.cache_data(ttl=300, show_spinner=False)
def load_customers(_db: DatabaseManager) -> pd.DataFrame:
    return _db.customer_segments()


@st.cache_data(ttl=300, show_spinner=False)
def load_payment(_db: DatabaseManager) -> pd.DataFrame:
    return _db.payment_method_stats()


@st.cache_data(ttl=300, show_spinner=False)
def load_city(_db: DatabaseManager) -> pd.DataFrame:
    return _db.city_performance()


@st.cache_data(ttl=300, show_spinner=False)
def load_kpis(_db: DatabaseManager) -> dict:
    return _db.kpis()


@st.cache_data(ttl=300, show_spinner=False)
def load_raw_orders(_db: DatabaseManager) -> pd.DataFrame:
    return _db.query(
        """SELECT o.order_id, c.first_name || ' ' || c.last_name AS customer,
                  o.order_date, o.status, o.payment_method,
                  o.total_amount, o.shipping_city
           FROM orders o JOIN customers c ON o.customer_id = c.customer_id
           ORDER BY o.order_date DESC LIMIT 5000"""
    )


# ── Chart helpers ──────────────────────────────────────────────────────────────
COLORS = [
    "#4F81BD",
    "#C0504D",
    "#9BBB59",
    "#8064A2",
    "#4BACC6",
    "#F79646",
    "#2C4770",
    "#70AD47",
]


def _fig(w=9, h=4):
    """Create a tight matplotlib figure."""
    fig, ax = plt.subplots(figsize=(w, h))
    fig.patch.set_facecolor("#FAFAFA")
    ax.set_facecolor("#FAFAFA")
    return fig, ax


def line_chart(
    df: pd.DataFrame, x: str, y: str, title: str, xlabel="", ylabel=""
) -> plt.Figure:
    """Simple line chart with markers."""
    fig, ax = _fig()
    ax.plot(
        df[x].astype(str), df[y], marker="o", color=COLORS[0], linewidth=2, markersize=5
    )
    ax.fill_between(range(len(df)), df[y], alpha=0.12, color=COLORS[0])
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", rotation=45, labelsize=7)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    return fig


def bar_chart(
    df: pd.DataFrame, x: str, y: str, title: str, xlabel="", ylabel=""
) -> plt.Figure:
    """Vertical bar chart."""
    fig, ax = _fig()
    bars = ax.bar(
        df[x].astype(str),
        df[y],
        color=[COLORS[i % len(COLORS)] for i in range(len(df))],
        edgecolor="white",
        linewidth=0.8,
    )
    # Value labels on top of bars
    for bar in bars:
        h = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            h * 1.01,
            f"${h:,.0f}",
            ha="center",
            va="bottom",
            fontsize=7,
        )
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", rotation=40, labelsize=8)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    return fig


def pie_chart(labels, values, title: str) -> plt.Figure:
    """Pie chart with percentage labels."""
    fig, ax = plt.subplots(figsize=(5, 4))
    fig.patch.set_facecolor("#FAFAFA")
    wedges, texts, autotexts = ax.pie(
        values,
        labels=labels,
        autopct="%1.1f%%",
        colors=COLORS[: len(labels)],
        startangle=140,
        pctdistance=0.82,
        wedgeprops={"edgecolor": "white", "linewidth": 1.5},
    )
    for t in autotexts:
        t.set_fontsize(8)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    fig.tight_layout()
    return fig


def scatter_chart(
    df: pd.DataFrame, x: str, y: str, title: str, xlabel="", ylabel=""
) -> plt.Figure:
    """Scatter plot — customer age vs lifetime value."""
    fig, ax = _fig(8, 4)
    sc = ax.scatter(
        df[x], df[y], alpha=0.4, s=18, c=df[y], cmap="Blues", edgecolors="none"
    )
    plt.colorbar(sc, ax=ax)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.legend(fontsize=8)
    ax.grid(linestyle="--", alpha=0.3)
    fig.tight_layout()
    return fig


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN APP
# ══════════════════════════════════════════════════════════════════════════════


def main():
    db = get_db()

    # ── Sidebar ───────────────────────────────────────────────────────────────
    with st.sidebar:
        st.title("🛒 E-commerce Analytics")
        st.markdown("---")

        # Navigation
        page = st.radio(
            "Navigate",
            [
                "📊 Overview",
                "📈 Revenue Trends",
                "🏷️ Products & Categories",
                "👥 Customer Insights",
                "💳 Payment & Orders",
                "🔍 SQL Explorer",
            ],
            label_visibility="collapsed",
        )

        st.markdown("---")
        st.subheader("Filters")

        # Year filter
        years_df = db.query(
            "SELECT DISTINCT order_year FROM orders ORDER BY order_year"
        )
        years = ["All Years"] + years_df["order_year"].astype(str).tolist()
        sel_year = st.selectbox("Year", years)
        year_val = None if sel_year == "All Years" else int(sel_year)

        # Status filter
        statuses = [
            "All",
            "Delivered",
            "Shipped",
            "Processing",
            "Cancelled",
            "Returned",
        ]
        sel_status = st.selectbox("Order Status", statuses)

        # Top-N products slider
        top_n = st.slider("Top N Products", min_value=5, max_value=20, value=10)

        st.markdown("---")
        st.caption("Data refreshes every 5 minutes")

    # ── Load all data ─────────────────────────────────────────────────────────
    kpis = load_kpis(db)
    revenue_mon = load_revenue_by_month(db, year_val)
    categories = load_category(db)
    top_products = load_top_products(db, top_n)
    status_dist = load_status(db)
    customers = load_customers(db)
    payment = load_payment(db)
    cities = load_city(db)
    raw_orders = load_raw_orders(db)

    # Apply status filter to orders table used in explorer
    if sel_status != "All":
        raw_orders = raw_orders[raw_orders["status"] == sel_status]

    # ══════════════════════════════════════════════════════════════════════════
    #  PAGE: OVERVIEW
    # ══════════════════════════════════════════════════════════════════════════
    if page == "📊 Overview":
        st.title("📊 Sales Overview")
        st.caption("All-time performance summary. Use sidebar to filter by year.")

        # ── KPI metrics ───────────────────────────────────────────────────────
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Total Revenue", f"${kpis['total_revenue']:,.0f}")
        c2.metric("Total Orders", f"{kpis['total_orders']:,}")
        c3.metric("Active Customers", f"{kpis['active_customers']:,}")
        c4.metric("Avg Order Value", f"${kpis['avg_order_value']:,.2f}")
        c5.metric("Cancellation Rate", f"{kpis['cancellation_rate']:.1f}%")

        st.markdown("---")

        # ── Revenue over time (line) + Category split (bar) ──────────────────
        col_l1, col_r1 = st.columns(2)
        with col_l1:
            st.subheader("Revenue by Month")
            if not revenue_mon.empty:
                fig = line_chart(
                    revenue_mon,
                    "period",
                    "revenue",
                    "Monthly Revenue",
                    "Month",
                    "Revenue ($)",
                )
                st.pyplot(fig)
                plt.close(fig)

        with col_r1:
            st.subheader("Revenue by Category")
            fig = bar_chart(
                categories,
                "category",
                "revenue",
                "Category Revenue",
                "Category",
                "Revenue ($)",
            )
            st.pyplot(fig)
            plt.close(fig)

        # ── Order status pie + Top cities bar ────────────────────────────────
        col_l2, col_r2 = st.columns(2)
        with col_l2:
            st.subheader("Order Status Distribution")
            fig = pie_chart(
                status_dist["status"].tolist(),
                status_dist["count"].tolist(),
                "Order Statuses",
            )
            st.pyplot(fig)
            plt.close(fig)

        with col_r2:
            st.subheader("Top 10 Cities by Revenue")
            top_cities = cities.head(10)
            fig = bar_chart(
                top_cities, "city", "revenue", "City Performance", "City", "Revenue ($)"
            )
            st.pyplot(fig)
            plt.close(fig)

    # ══════════════════════════════════════════════════════════════════════════
    #  PAGE: REVENUE TRENDS
    # ══════════════════════════════════════════════════════════════════════════
    elif page == "📈 Revenue Trends":
        st.title("📈 Revenue Trends")

        c1, c2, c3 = st.columns(3)
        c1.metric("Total Revenue", f"${kpis['total_revenue']:,.0f}")
        c2.metric("Total Orders", f"{kpis['total_orders']:,}")
        c3.metric("Avg Order Value", f"${kpis['avg_order_value']:,.2f}")

        st.markdown("---")

        # Monthly revenue line
        st.subheader("Monthly Revenue Trend")
        if revenue_mon.empty:
            st.info("No data for the selected year.")
        else:
            fig = line_chart(
                revenue_mon,
                "period",
                "revenue",
                "Revenue ($) per Month",
                "Month",
                "Revenue ($)",
            )
            st.pyplot(fig)
            plt.close(fig)

        # Average order value line
        st.subheader("Average Order Value per Month")
        if not revenue_mon.empty:
            fig2, ax2 = _fig()
            ax2.plot(
                revenue_mon["period"].astype(str),
                revenue_mon["avg_order_value"],
                marker="s",
                color=COLORS[2],
                linewidth=2,
                markersize=5,
            )
            ax2.set_title("Avg Order Value ($/order)", fontsize=13, fontweight="bold")
            ax2.tick_params(axis="x", rotation=45, labelsize=7)
            ax2.yaxis.set_major_formatter(
                mticker.FuncFormatter(lambda v, _: f"${v:,.0f}")
            )
            ax2.grid(axis="y", linestyle="--", alpha=0.4)
            fig2.tight_layout()
            st.pyplot(fig2)
            plt.close(fig2)

        # Monthly data table
        with st.expander("View monthly data table"):
            st.dataframe(
                revenue_mon.rename(
                    columns={
                        "period": "Month",
                        "total_orders": "Orders",
                        "revenue": "Revenue ($)",
                        "avg_order_value": "Avg Order ($)",
                    }
                ).set_index("Month"),
                width="stretch",
            )

    # ══════════════════════════════════════════════════════════════════════════
    #  PAGE: PRODUCTS & CATEGORIES
    # ══════════════════════════════════════════════════════════════════════════
    elif page == "🏷️ Products & Categories":
        st.title("🏷️ Products & Categories")

        col_l, col_r = st.columns(2)
        with col_l:
            st.subheader("Revenue by Category")
            fig = bar_chart(
                categories,
                "category",
                "revenue",
                "Category Revenue",
                "Category",
                "Revenue ($)",
            )
            st.pyplot(fig)
            plt.close(fig)

        with col_r:
            st.subheader("Units Sold by Category")
            fig2, ax = _fig()
            ax.barh(
                categories["category"],
                categories["units_sold"],
                color=COLORS[: len(categories)],
            )
            ax.set_xlabel("Units Sold")
            ax.set_title("Units Sold per Category", fontsize=13, fontweight="bold")
            ax.grid(axis="x", linestyle="--", alpha=0.4)
            fig2.tight_layout()
            st.pyplot(fig2)
            plt.close(fig2)

        st.markdown("---")
        st.subheader(f"Top {top_n} Products by Revenue")

        # Horizontal bar for top products
        fig3, ax3 = _fig(9, 5)
        ax3.barh(
            top_products["product_name"].str[:35],
            top_products["revenue"],
            color=[COLORS[i % len(COLORS)] for i in range(len(top_products))],
        )
        ax3.set_xlabel("Revenue ($)")
        ax3.set_title(f"Top {top_n} Products", fontsize=13, fontweight="bold")
        ax3.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
        ax3.invert_yaxis()
        ax3.grid(axis="x", linestyle="--", alpha=0.4)
        fig3.tight_layout()
        st.pyplot(fig3)
        plt.close(fig3)

        with st.expander("Full product table"):
            st.dataframe(
                top_products[
                    [
                        "product_name",
                        "category",
                        "price",
                        "rating",
                        "units_sold",
                        "revenue",
                    ]
                ].rename(
                    columns={
                        "product_name": "Product",
                        "category": "Category",
                        "price": "Price ($)",
                        "rating": "Rating",
                        "units_sold": "Units Sold",
                        "revenue": "Revenue ($)",
                    }
                ),
                width="stretch",
            )

    # ══════════════════════════════════════════════════════════════════════════
    #  PAGE: CUSTOMER INSIGHTS
    # ══════════════════════════════════════════════════════════════════════════
    elif page == "👥 Customer Insights":
        st.title("👥 Customer Insights")

        c1, c2, c3 = st.columns(3)
        c1.metric("Active Customers", f"{kpis['active_customers']:,}")
        c2.metric("Avg Lifetime Value", f"${customers['lifetime_value'].mean():,.2f}")
        c3.metric("Avg Orders/Customer", f"{customers['orders_count'].mean():.1f}")

        st.markdown("---")

        col_l, col_r = st.columns(2)

        with col_l:
            st.subheader("Age vs Lifetime Value")
            fig = scatter_chart(
                customers.sample(min(800, len(customers)), random_state=42),
                "age",
                "lifetime_value",
                "Customer Age vs Lifetime Value",
                "Age",
                "Lifetime Value ($)",
            )
            st.pyplot(fig)
            plt.close(fig)

        with col_r:
            st.subheader("Gender Distribution")
            gender_data = db.query(
                "SELECT gender, COUNT(*) AS count FROM customers GROUP BY gender"
            )
            fig2 = pie_chart(
                gender_data["gender"].tolist(),
                gender_data["count"].tolist(),
                "Customers by Gender",
            )
            st.pyplot(fig2)
            plt.close(fig2)

        # Premium vs Standard
        st.subheader("Premium vs Standard Customers — Revenue Contribution")
        prem_data = db.query("""
            SELECT
                CASE WHEN c.is_premium=1 THEN 'Premium' ELSE 'Standard' END AS segment,
                COUNT(DISTINCT o.order_id)           AS orders,
                ROUND(SUM(o.total_amount), 2)        AS revenue,
                ROUND(AVG(o.total_amount), 2)        AS avg_order
            FROM orders o
            JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.status != 'Cancelled'
            GROUP BY segment
        """)
        col_a, col_b = st.columns(2)
        with col_a:
            fig3 = bar_chart(
                prem_data,
                "segment",
                "revenue",
                "Revenue by Segment",
                "Segment",
                "Revenue ($)",
            )
            st.pyplot(fig3)
            plt.close(fig3)
        with col_b:
            fig4 = bar_chart(
                prem_data,
                "segment",
                "avg_order",
                "Avg Order by Segment",
                "Segment",
                "Avg Order ($)",
            )
            st.pyplot(fig4)
            plt.close(fig4)

        with st.expander("Top 50 Customers by Lifetime Value"):
            st.dataframe(
                customers.head(50)[
                    [
                        "customer_id",
                        "city",
                        "age",
                        "gender",
                        "is_premium",
                        "orders_count",
                        "lifetime_value",
                        "avg_order_value",
                    ]
                ].rename(
                    columns={
                        "customer_id": "ID",
                        "city": "City",
                        "age": "Age",
                        "gender": "Gender",
                        "is_premium": "Premium",
                        "orders_count": "Orders",
                        "lifetime_value": "Lifetime ($)",
                        "avg_order_value": "Avg Order ($)",
                    }
                ),
                width="stretch",
            )

    # ══════════════════════════════════════════════════════════════════════════
    #  PAGE: PAYMENT & ORDERS
    # ══════════════════════════════════════════════════════════════════════════
    elif page == "💳 Payment & Orders":
        st.title("💳 Payment Methods & Order Details")

        col_l, col_r = st.columns(2)
        with col_l:
            st.subheader("Revenue by Payment Method")
            fig = bar_chart(
                payment,
                "payment_method",
                "revenue",
                "Payment Method Revenue",
                "Method",
                "Revenue ($)",
            )
            st.pyplot(fig)
            plt.close(fig)

        with col_r:
            st.subheader("Orders by Payment Method")
            fig2 = pie_chart(
                payment["payment_method"].tolist(),
                payment["orders"].tolist(),
                "Orders by Payment Method",
            )
            st.pyplot(fig2)
            plt.close(fig2)

        st.markdown("---")
        st.subheader("Order Status Breakdown")
        col_a, col_b = st.columns(2)
        with col_a:
            fig3 = pie_chart(
                status_dist["status"].tolist(),
                status_dist["count"].tolist(),
                "Order Status Distribution",
            )
            st.pyplot(fig3)
            plt.close(fig3)

        with col_b:
            st.dataframe(
                status_dist.rename(columns={"status": "Status", "count": "Orders"}),
                width="stretch",
                hide_index=True,
            )

        st.markdown("---")
        st.subheader(
            f"Recent Orders {'— ' + sel_status if sel_status != 'All' else ''}"
        )
        st.dataframe(raw_orders.head(200), width="stretch", hide_index=True)

    # ══════════════════════════════════════════════════════════════════════════
    #  PAGE: SQL EXPLORER
    # ══════════════════════════════════════════════════════════════════════════
    elif page == "🔍 SQL Explorer":
        st.title("🔍 SQL Explorer")
        st.caption("Run any read-only SQL query against the live database.")

        # Preset queries for convenience
        PRESETS = {
            "Top 10 Products by Revenue": """
SELECT p.product_name, p.category,
       SUM(oi.quantity) AS units_sold,
       ROUND(SUM(oi.line_total), 2) AS revenue
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
JOIN orders   o ON oi.order_id   = o.order_id
WHERE o.status != 'Cancelled'
GROUP BY p.product_id
ORDER BY revenue DESC
LIMIT 10;""",
            "Monthly Revenue (last 12 months)": """
SELECT order_year, order_month,
       COUNT(*) AS orders,
       ROUND(SUM(total_amount), 2) AS revenue
FROM orders
WHERE status != 'Cancelled'
GROUP BY order_year, order_month
ORDER BY order_year DESC, order_month DESC
LIMIT 12;""",
            "Customer Lifetime Value (top 20)": """
SELECT c.first_name || ' ' || c.last_name AS customer,
       c.city, c.is_premium,
       COUNT(o.order_id)              AS orders,
       ROUND(SUM(o.total_amount), 2)  AS lifetime_value
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
WHERE o.status != 'Cancelled'
GROUP BY c.customer_id
ORDER BY lifetime_value DESC
LIMIT 20;""",
            "Revenue by Payment Method": """
SELECT payment_method,
       COUNT(*)                     AS orders,
       ROUND(SUM(total_amount), 2)  AS revenue,
       ROUND(AVG(total_amount), 2)  AS avg_order
FROM orders
WHERE status != 'Cancelled'
GROUP BY payment_method
ORDER BY revenue DESC;""",
            "Category Performance": """
SELECT p.category,
       COUNT(DISTINCT o.order_id)    AS orders,
       SUM(oi.quantity)              AS units_sold,
       ROUND(SUM(oi.line_total), 2)  AS revenue,
       ROUND(AVG(p.rating), 2)       AS avg_rating
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
JOIN orders   o ON oi.order_id   = o.order_id
WHERE o.status != 'Cancelled'
GROUP BY p.category
ORDER BY revenue DESC;""",
            "Custom Query": "",
        }

        selected = st.selectbox("Choose a preset query", list(PRESETS.keys()))
        sql_input = st.text_area(
            "SQL Query",
            value=PRESETS[selected],
            height=180,
            placeholder="SELECT * FROM orders LIMIT 10;",
        )

        col_run, col_info = st.columns([1, 4])
        run_btn = col_run.button("▶ Run Query", type="primary")
        col_info.caption("Tables: `customers`, `products`, `orders`, `order_items`")

        if run_btn and sql_input.strip():
            # Safety: only allow SELECT statements
            if not sql_input.strip().upper().startswith("SELECT"):
                st.error("Only SELECT queries are allowed in the explorer.")
            else:
                try:
                    with st.spinner("Running…"):
                        result_df = db.query(sql_input)
                    st.success(f"Returned {len(result_df):,} row(s)")
                    st.dataframe(result_df, width="stretch", hide_index=True)

                    # If result has two numeric columns, offer a quick chart
                    num_cols = result_df.select_dtypes(
                        include="number"
                    ).columns.tolist()
                    str_cols = result_df.select_dtypes(include="str").columns.tolist()
                    if len(num_cols) >= 1 and len(str_cols) >= 1:
                        with st.expander("Quick chart from query results"):
                            chart_x = st.selectbox("X axis", str_cols, key="cx")
                            chart_y = st.selectbox("Y axis", num_cols, key="cy")
                            chart_t = st.selectbox(
                                "Chart type", ["Bar", "Line", "Pie"], key="ct"
                            )
                            if chart_t == "Bar":
                                fig = bar_chart(
                                    result_df.head(20), chart_x, chart_y, "Query Result"
                                )
                            elif chart_t == "Line":
                                fig = line_chart(
                                    result_df.head(20), chart_x, chart_y, "Query Result"
                                )
                            else:
                                fig = pie_chart(
                                    result_df[chart_x].head(10).tolist(),
                                    result_df[chart_y].head(10).tolist(),
                                    "Query Result",
                                )
                            st.pyplot(fig)
                            plt.close(fig)
                except Exception as e:
                    st.error(f"Query error: {e}")

        # Schema reference
        with st.expander("Database Schema Reference"):
            st.markdown("""
**customers** — `customer_id`, `first_name`, `last_name`, `email`, `phone`, `city`, `state`, `age`, `gender`, `signup_date`, `is_premium`, `signup_year`, `signup_month`
                        
**products** — `product_id`, `product_name`, `category`, `brand`, `price`, `cost_price`, `stock`, `rating`, `reviews_count`

**orders** — `order_id`, `customer_id`, `order_date`, `status`, `payment_method`, `total_amount`, `shipping_city`, `order_year`, `order_month`, `order_quarter`

**order_items** — `item_id`, `order_id`, `product_id`, `quantity`, `unit_price`, `discount`, `line_total`
            """)


if __name__ == "__main__":
    main()
