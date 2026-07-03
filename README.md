# E-commerce Sales Analytics Dashboard

An interactive analytics dashboard built with **Python · Pandas · NumPy · Matplotlib · SQLite · Streamlit**.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the dashboard (data is auto-generated on first launch)
streamlit run app.py
```

The app opens at **http://localhost:8501**.  
On the first run it generates ~6,000 orders, 1,000 customers, and 120 products automatically — no manual setup needed.

---

## Project Structure

```
streamlit-app/
├── app.py                      # Streamlit entry point
├── requirements.txt            # Python dependencies
├── README.md                   # This file
│
├── .streamlit/
│   └── config.toml             # Server config (port, headless)
│
├── data/
│   └── ecommerce.db            # SQLite database (auto-created)
│
├── database/
│   └── db_manager.py           # Schema, inserts, SQL query helpers
│
└── scripts/
    └── generate_data.py        # Realistic dummy-data generator
```

---

## Pages

| Page | What you'll see |
|------|----------------|
| 📊 Overview | KPI cards, monthly revenue, category split, city map |
| 📈 Revenue Trends | Line charts for revenue & average order value |
| 🏷️ Products & Categories | Category bars, top-N product horizontal bar |
| 👥 Customer Insights | Age vs LTV scatter, gender pie, premium segments |
| 💳 Payment & Orders | Payment method revenue, order status breakdown |
| 🔍 SQL Explorer | Run custom SELECT queries with instant charts |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| UI | Streamlit 1.57 |
| Data wrangling | Pandas 3, NumPy 2 |
| Visualisation | Matplotlib 3.10 |
| Database | SQLite (built-in) |
| Fake data | Faker |

---

## Data Generation Details

The generator (`scripts/generate_data.py`) produces:

- **1,000 customers** — realistic names, cities, ages (normal distribution), 25% premium
- **120 products** — 8 categories, log-normal pricing ($5–$1,500), stock levels
- **6,000 orders** — geometric item counts, seasonal spread over 2 years, weighted by premium status
- **~12,000 line items** — per-item quantity, random discounts

**Deliberate data quality issues injected for cleaning demos:**
- ~3% null emails → filled with placeholder
- ~2% null phone numbers → filled with "N/A"
- 20 duplicate customer rows → removed with `drop_duplicates()`
- Ages outside 18–90 → filtered out
- Orders with zero/negative totals → removed

---

## SQL Highlights

All analytics use pure SQL with joins, GROUP BY, and aggregates:

```sql
-- Revenue by category (3-table join)
SELECT p.category,
       COUNT(DISTINCT o.order_id) AS total_orders,
       ROUND(SUM(oi.line_total), 2) AS revenue
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
JOIN orders   o ON oi.order_id   = o.order_id
WHERE o.status != 'Cancelled'
GROUP BY p.category
ORDER BY revenue DESC;
```

---

## Regenerating Data

Delete `data/ecommerce.db` and restart the app — fresh data will be generated automatically.

Or run the generator script directly:

```bash
python -m scripts.generate_data
```
