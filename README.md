# CeylonLeaf Tea Industries — ERP-to-Analytics Platform

An end-to-end data platform simulating a real tea manufacturing/distribution
business: **Odoo ERP → PostgreSQL → local data engineering pipeline
(Bronze/Silver/Gold) → Power BI**, with a planned migration to **Microsoft
Fabric** and a demand-forecasting ML component.

Built as a portfolio project demonstrating ERP systems, data engineering,
business intelligence, and (eventually) applied ML — for internship/job
readiness in Data Science, Business Systems, and Data Engineering roles.

---

## Company Profile (Synthetic)

| Field | Value |
|---|---|
| Company | CeylonLeaf Tea Industries (Pvt) Ltd |
| Industry | Tea manufacturing & distribution |
| Location | Sri Lanka |
| Odoo Database | `ceylonleaf_erp` |
| Odoo Version | 19 Community |

---

## Architecture

```
Odoo 19 (operational ERP)
    ↓
PostgreSQL (ceylonleaf_erp)
    ↓
Bronze  — raw extraction, Parquet, snapshot-dated
    ↓
Silver  — cleaned, typed, business-rule-validated
    ↓
Gold    — star schema (facts + dimensions)
    ↓
Power BI Desktop — dashboards

Future:
    PostgreSQL → Fabric Data Factory → OneLake/Lakehouse
                → Bronze/Silver/Gold (Fabric-native) → Semantic Model → Power BI
```

---

## Tech Stack

- **ERP:** Odoo 19 Community
- **Database:** PostgreSQL
- **Data generation:** Python + Odoo XML-RPC API
- **Pipeline:** Python, pandas, SQLAlchemy, PyArrow (Parquet)
- **BI:** Power BI Desktop
- **Planned:** Microsoft Fabric (Data Factory, Lakehouse, Semantic Model),
  XGBoost/Prophet for demand forecasting

---

## Project Structure

```
ceylonleaf-erp-analytics/
├── 01_odoo_generator/          # Synthetic data generation (Phase 2)
│   ├── config.py                # credentials — gitignored
│   ├── poc_generator.py         # master data + transactions
│   ├── validate_existing_pickings.py
│   ├── seed_fix.py              # opening stock seeding
│   └── backdate_stock_moves.py  # aligns stock_move dates to order dates
│
├── 02_verify/                   # DBeaver SQL verification queries (Phase 3)
│
├── 03_pipeline/                 # Local data engineering (Phase 4)
│   ├── extract/
│   │   └── extract_bronze.py    # PostgreSQL → Parquet (Bronze)
│   ├── silver/
│   │   └── transform_silver.py  # cleaning, typing, validation
│   └── gold/
│       └── build_gold.py        # star schema build
│
├── 04_powerbi/                  # Power BI Desktop file (Phase 5)
│
├── 05_fabric/                   # Fabric implementation (Phase 7 — pending trial access)
│
├── 06_ml/                       # Demand forecasting (Phase 8 — pending)
│
├── data/                        # Pipeline output — gitignored
│   ├── bronze/                   # dated snapshots per table
│   ├── silver/                   # current clean state per table
│   └── gold/                     # star schema, Power BI source
│
└── docs/
    └── architecture.md
```

---

## Data Model (Gold Layer — Star Schema)

**Dimensions:**
- `DimCustomer` — 10 synthetic Sri Lankan retail/hospitality customers
- `DimSupplier` — 2 tea estate suppliers
- `DimProduct` — 10 tea products across 4 categories
- `DimWarehouse` — 2 warehouses (Colombo, Kandy)
- `DimDate` — full calendar, 2024–2026, with peak-season flagging

**Facts:**
- `FactSales` — one row per sales order line
- `FactPurchases` — one row per purchase order line, includes derived `lead_time_days`
- `FactInventory` — one row per stock move, includes resolved `warehouse_id`

---

## Setup & Run Order

**Prerequisites:** Odoo 19 running locally, PostgreSQL, Python 3.11+, Power BI Desktop

```bash
# 1. Generate synthetic ERP data
cd 01_odoo_generator
python poc_generator.py
python seed_fix.py                    # opening stock
python validate_existing_pickings.py  # confirm deliveries/receipts
python backdate_stock_moves.py        # align move dates to order dates

# 2. Run the local pipeline
cd ../03_pipeline/extract
python extract_bronze.py

cd ../silver
python transform_silver.py

cd ../gold
python build_gold.py

# 3. Open Power BI Desktop, connect to /data/gold, refresh
```

---

## Current Status

| Phase | Status |
|---|---|
| 1 — Odoo data model understanding | Complete |
| 2 — Synthetic data generator (PoC scale) | Complete — 12 partners, 10 products, 20 SOs, 5 POs |
| 3 — Odoo ↔ PostgreSQL verification | Complete |
| 4 — Local Bronze/Silver/Gold pipeline | Complete |
| 5 — Power BI dashboards | In progress — Executive Dashboard built, Inventory Dashboard in progress |
| 6 — Fabric concepts (learning) | Not started |
| 7 — Fabric implementation | Blocked on trial/capacity access |
| 8 — Demand forecasting (ML) | Not started |

---

## Known Limitations (Honest Documentation)

- **PoC scale only** — 20 sales orders / 5 purchase orders. Full-scale
  generation (~50,000 sales orders) is designed but not yet run.
- **`Units In Stock` measure** currently sums all completed movement
  volume rather than netting inbound vs. outbound — a true on-hand
  balance calculation is a planned refinement.
- **Odoo jsonb fields** — translatable fields (e.g. `product_template.name`)
  and company-dependent fields (e.g. `product_product.standard_price`) are
  stored as `jsonb` in PostgreSQL and require explicit unwrapping in raw SQL.
- **`stock_move.date`** originally reflected processing time rather than
  business transaction date; corrected via `backdate_stock_moves.py` to
  align with each move's originating order date.

---

## Business Questions This Platform Answers

- Which products and customers generate the most revenue?
- What are monthly/seasonal sales trends?
- Which warehouse holds the most inventory activity?
- Which suppliers have the longest lead times?
- What should the company purchase next? *(planned — Phase 8)*

---

## Author

Senan — Data Science undergraduate, SLIIT.
Built as a portfolio project for ERP/Business Systems, Data Engineering,
and BI/Analytics internship applications.