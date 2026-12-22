# Predictive and Prescriptive Analytics Engine for E-Commerce

[![CI](https://github.com/kevalrakholiya/Predictive_and_Prescriptive_Analytics_Engine/actions/workflows/ci.yml/badge.svg)](https://github.com/kevalrakholiya/Predictive_and_Prescriptive_Analytics_Engine/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-star%20schema-4169E1)

## Overview

This project presents an end-to-end data engineering and analytics solution built on a Brazilian e-commerce dataset. It demonstrates how raw transactional data can be transformed into a structured data warehouse and leveraged for advanced analytics and business intelligence.

The system integrates ETL pipelines, a PostgreSQL-based warehouse, and Power BI dashboards to support descriptive, predictive, and prescriptive analytics use cases. The primary goal is to enable data-driven decision-making by providing clean, reliable, and query-optimized data.

### Highlights

- **Star-schema warehouse** in PostgreSQL: 3 fact tables and 7 dimensions, including an SCD Type 2 customer dimension, 29 indexes and business-rule constraints
- **Pentaho ETL**: one job orchestrating 10 transformations over the 9 Olist source files
- **Predictive**: a decision tree that predicts customer satisfaction (4–5 star reviews)
- **Prescriptive**: a linear-programming model (PuLP) that re-plans delivery routes for lower cost
- **Tested and automated**: a Python package with 41 data-quality checks, plus CI that builds the warehouse in PostgreSQL and runs every analytical query on each push

---

## Credits and authorship

The original warehouse design, Pentaho ETL, SQL, analysis notebooks and Power BI dashboard were built as the **Group 1 home exam for BID3000: Business Intelligence and Data Warehouse (Autumn 2025, Prof. Peyman Teymoori)**. The project's original data dictionary credits **Lidor Shachar, Andreas Moen and Lars Andreas Strand** as its authors. The original ERD, data dictionary and user guide are in this repository's history (removed in commit `d061e6d`).

**My work (Keval Rakholiya)** in this repository adds the engineering around that warehouse:

- the `analytics_engine` package: 41 SQL data-quality checks and a reproducible model-training step
- a synthetic seed dataset and PostgreSQL integration tests
- GitHub Actions CI that applies the schema to a real Postgres 16 database and runs every analytical query
- the Makefile, cleanup of duplicate exports, and the rewritten documentation

## Results

From the notebook runs on the full Olist dataset (exports in [`Analytics/`](Analytics)):

| Analysis | Result |
|---|---|
| Customer satisfaction model (decision tree) | **71.2%** test accuracy, **0.80** F1, **72.1% ± 0.9%** 5-fold CV accuracy |
| Top satisfaction drivers | Delivery delay (**59.7%** of feature importance), item count (24.3%), actual delivery days (11.5%) |
| Delivery route optimization (LP) | **7.3%** lower delivery cost across 110,556 shipments |

<p align="center">
  <img src="Analytics/predictive_exports/feature_importance_satisfaction.png" width="49%" alt="Feature importance for the satisfaction model">
  <img src="Analytics/predictive_exports/confusion_matrix_satisfaction.png" width="49%" alt="Confusion matrix for the satisfaction model">
</p>
<p align="center">
  <img src="Analytics/prescriptive_exports/delivery_optimization_dashboard.png" width="98%" alt="Delivery optimization dashboard">
</p>

---

## Architecture

```mermaid
flowchart LR
    A[Olist CSV files<br/>9 source tables] --> B[Pentaho Data Integration<br/>extract_transform_load.kjb]
    B --> C[(PostgreSQL warehouse<br/>3 facts · 7 dimensions)]
    C --> Q{{analytics_engine<br/>data-quality checks}}
    C --> D[Descriptive<br/>SQL + Python]
    C --> E[Predictive<br/>decision tree]
    C --> F[Prescriptive<br/>linear programming]
    C --> G[Power BI dashboard]
```

---

## Data Source

The dataset used in this project is publicly available:

- Brazilian E-Commerce Public Dataset by Olist
  https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

### Steps to Download Data

1. Visit the dataset link above
2. Download the dataset (ZIP format)
3. Extract the CSV files into the `Data/` directory of this repository (it is git-ignored)

---

## Data Warehouse Design

The warehouse is modeled using a star schema to optimize analytical queries ([`Database/schema_creation.sql`](Database/schema_creation.sql)).

### Fact Tables

| Table | Grain | Key measures |
|---|---|---|
| `fact_sales` | one row per order item | item price, freight, total item value, payment value |
| `fact_delivery_performance` | one row per order | estimated vs. actual delivery days, delay, on-time flag, performance score |
| `fact_customer_reviews` | one row per review | review score, positive/negative flags |

### Dimension Tables

- `dim_date` (calendar with weekday, month, quarter and weekend flags)
- `dim_customer` (SCD Type 2 with effective/expiry dates)
- `dim_product` (with derived volume and size category)
- `dim_seller`
- `dim_geography`
- `dim_payment_type`
- `dim_order_status`

This design enables efficient aggregation and slicing across business dimensions. [`Database/analytical_queries.sql`](Database/analytical_queries.sql) holds 10 analytical queries: year-over-year growth, seasonality, ROLLUP drill-downs, window-function rankings and moving averages, and customer and seller KPIs.

---

## ETL Pipeline

ETL pipelines are implemented using Pentaho Data Integration: one job ([`ETL/extract_transform_load.kjb`](ETL/extract_transform_load.kjb)) runs a transformation per dimension and fact table.

### Key Responsibilities

- Extract data from CSV files
- Clean and standardize inconsistent records
- Handle missing values and duplicates
- Transform data into dimension and fact tables
- Load processed data into PostgreSQL

---

## Data Quality

After a load, `analytics_engine` validates the warehouse with 41 checks:

| Category | What is checked |
|---|---|
| Row counts | every fact and dimension table is populated |
| Referential integrity | each of the 14 fact → dimension foreign keys resolves |
| Uniqueness | the declared grain of each fact, and dimension business keys |
| Completeness | required measures and attributes are not null |
| Business rules | `total_item_value = item_price + freight_value`, non-negative money, review scores 1–5, delivered orders have a delivery date, one current SCD2 row per customer |

```bash
python -m analytics_engine check
# Data quality: 41/41 checks passed
```

---

## Project Structure

```text
Predictive_and_Prescriptive_Analytics_Engine/
├── Analytics/
│   ├── descriptive_analysis.ipynb     # statistics, correlations, monthly and geographic trends
│   ├── predictive_analysis.ipynb      # customer satisfaction decision tree
│   ├── prescriptive_analysis.ipynb    # delivery route optimization (PuLP)
│   ├── descriptive_exports/           # CSV and chart outputs
│   ├── predictive_exports/
│   └── prescriptive_exports/
├── analytics_engine/                  # Python package
│   ├── quality.py                     # data-quality checks
│   ├── features.py                    # satisfaction feature engineering
│   ├── model.py                       # model training and evaluation
│   ├── cli.py                         # `python -m analytics_engine check | train`
│   └── sql/satisfaction_features.sql
├── Dashboard/
│   └── BI_Dashboard.pbix
├── Database/
│   ├── schema_creation.sql
│   └── analytical_queries.sql
├── ETL/                               # Pentaho job (.kjb) and transformations (.ktr)
├── Screenshots/
│   └── BI_Dashboard.pdf
├── tests/
│   ├── fixtures/seed_synthetic.sql    # small synthetic data set for the schema
│   ├── test_quality.py
│   ├── test_features_and_model.py
│   └── test_warehouse_postgres.py     # integration tests against PostgreSQL
├── .github/workflows/ci.yml
├── Makefile
└── pyproject.toml
```

---

## Getting Started

### 1. Clone Repository

```bash
git clone https://github.com/kevalrakholiya/Predictive_and_Prescriptive_Analytics_Engine.git
cd Predictive_and_Prescriptive_Analytics_Engine
make setup            # pip install -e ".[dev]"
```

### 2. Set Up Database

Install PostgreSQL, then create the warehouse and apply the schema:

```bash
make db PGDATABASE=dw   # the ETL connection is named "dw" (localhost)
```

Point the notebooks and the CLI at it with a `.env` file:

```bash
DB_URL=postgresql+psycopg://postgres:<password>@localhost:5432/dw
```

### 3. Run ETL Pipelines

- Open Pentaho Data Integration (Spoon)
- Open `ETL/extract_transform_load.kjb`
- Update the CSV input paths in each transformation to your `Data/` folder, and the `dw` connection credentials
- Run the job to populate the warehouse, then validate it with `make check`

### 4. Run the Analytics

```bash
pip install -e ".[notebooks]"
jupyter notebook Analytics/
```

Or train the satisfaction model from the command line: `make train`.

### 5. Launch Dashboard

- Open Power BI Desktop
- Load `Dashboard/BI_Dashboard.pbix`
- Connect to the PostgreSQL database
- Refresh data

### Try it without the Kaggle data

`tests/fixtures/seed_synthetic.sql` loads a small synthetic data set that satisfies every constraint in the schema:

```bash
make db seed queries check PGDATABASE=olist_dw
```

---

## Testing

```bash
make test       # unit tests: quality checks on SQLite, feature engineering, model training
make test-db    # rebuilds the database, loads synthetic data, runs everything incl. PostgreSQL tests
make lint       # ruff
```

On every push, [GitHub Actions](.github/workflows/ci.yml) lints and unit-tests the package, then starts PostgreSQL 16, applies the schema, loads the synthetic data, and runs all 10 analytical queries, the data-quality checks, the integration tests and a model training run.
