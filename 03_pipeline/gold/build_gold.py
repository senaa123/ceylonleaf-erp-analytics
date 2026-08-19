"""
CeylonLeaf Tea Industries (Pvt) Ltd
Phase 4 — Gold Layer (Star Schema)

Reads clean Silver tables and builds a business-ready star schema:

    Fact tables:
        FactSales       — one row per sale order line
        FactPurchases   — one row per purchase order line
        FactInventory   — one row per stock move

    Dimension tables:
        DimCustomer
        DimSupplier
        DimProduct
        DimWarehouse
        DimDate         — generated calendar, 2024-01-01 to 2026-12-31

Gold is the only layer Power BI should connect to.
"""

import pandas as pd
from pathlib import Path
from datetime import datetime

SILVER_ROOT = Path("../data/silver")
GOLD_ROOT = Path("../data/gold")

DIMDATE_START = "2024-01-01"
DIMDATE_END = "2026-12-31"


# ─── HELPERS ────────────────────────────────────────────────────────────────
def read_silver(table_name: str) -> pd.DataFrame:
    path = SILVER_ROOT / table_name / f"{table_name}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"Silver table not found: {path}")
    print(f"  Reading {table_name}")
    return pd.read_parquet(path)


def write_gold(df: pd.DataFrame, table_name: str):
    out_dir = GOLD_ROOT / table_name
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{table_name}.parquet"
    df.to_parquet(out_path, index=False, engine="pyarrow")
    print(f"  → {len(df)} rows written to {out_path}")


# ─── DIMENSIONS ───────────────────────────────────────────────────────────────
def build_dim_date():
    print("\n── DimDate")

    dates = pd.date_range(start=DIMDATE_START, end=DIMDATE_END, freq="D")
    df = pd.DataFrame({"date": dates})

    df["date_key"] = df["date"].dt.strftime("%Y%m%d").astype(int)
    df["year"] = df["date"].dt.year
    df["quarter"] = df["date"].dt.quarter
    df["month"] = df["date"].dt.month
    df["month_name"] = df["date"].dt.strftime("%B")
    df["day"] = df["date"].dt.day
    df["day_of_week"] = df["date"].dt.dayofweek + 1   # 1 = Monday
    df["day_name"] = df["date"].dt.strftime("%A")
    df["is_weekend"] = df["day_of_week"].isin([6, 7])
    df["week_of_year"] = df["date"].dt.isocalendar().week

    # Sri Lanka tea business context: tag Q4/Q1 as peak season
    # (Christmas/New Year export demand — adjust later with real seasonality data)
    df["is_peak_season"] = df["quarter"].isin([1, 4])

    write_gold(df, "DimDate")
    return df


def build_dim_customer(partners: pd.DataFrame):
    print("\n── DimCustomer")

    df = partners[partners["is_customer"]].copy()
    df = df.rename(columns={"id": "customer_id", "name": "customer_name"})
    df = df[["customer_id", "customer_name", "email", "phone", "city", "country_id"]]

    write_gold(df, "DimCustomer")
    return df


def build_dim_supplier(partners: pd.DataFrame):
    print("\n── DimSupplier")

    df = partners[partners["is_supplier"]].copy()
    df = df.rename(columns={"id": "supplier_id", "name": "supplier_name"})
    df = df[["supplier_id", "supplier_name", "email", "phone", "city", "country_id"]]

    write_gold(df, "DimSupplier")
    return df


def build_dim_product(templates: pd.DataFrame):
    print("\n── DimProduct")

    df = templates.rename(columns={"id": "product_id", "name": "product_name"})
    df = df[[
        "product_id", "product_name", "category_name",
        "list_price", "standard_price", "margin", "margin_pct"
    ]]

    write_gold(df, "DimProduct")
    return df


def build_dim_warehouse(warehouses: pd.DataFrame):
    print("\n── DimWarehouse")

    df = warehouses.rename(columns={"id": "warehouse_id", "name": "warehouse_name"})
    df = df[["warehouse_id", "warehouse_name", "code"]]

    write_gold(df, "DimWarehouse")
    return df


# ─── FACTS ────────────────────────────────────────────────────────────────────
def build_fact_sales(orders: pd.DataFrame, lines: pd.DataFrame, variants: pd.DataFrame):
    print("\n── FactSales")

    # sale_order_line.product_id references product_product, not product_template
    # map variant -> template so it joins cleanly to DimProduct (which is template-level)
    variant_to_template = variants[["id", "product_tmpl_id"]].rename(
        columns={"id": "product_id", "product_tmpl_id": "product_tmpl_id"}
    )

    df = lines.merge(variant_to_template, on="product_id", how="left")

    df = df.merge(
        orders[["id", "partner_id", "warehouse_id", "date_order", "client_order_ref"]],
        left_on="order_id", right_on="id", how="left", suffixes=("", "_order")
    )

    df["date_key"] = df["date_order"].dt.strftime("%Y%m%d").astype(int)
    df["revenue"] = df["product_uom_qty"] * df["price_unit"]

    df = df.rename(columns={
        "id": "sales_line_id",
        "order_id": "sales_order_id",
        "partner_id": "customer_id",
        "product_tmpl_id": "product_id_fk",
    })

    df = df[[
        "sales_line_id", "sales_order_id", "client_order_ref",
        "customer_id", "product_id_fk", "warehouse_id", "date_key",
        "product_uom_qty", "price_unit", "revenue"
    ]].rename(columns={"product_id_fk": "product_id"})

    write_gold(df, "FactSales")
    return df


def build_fact_purchases(orders: pd.DataFrame, lines: pd.DataFrame, variants: pd.DataFrame):
    print("\n── FactPurchases")

    variant_to_template = variants[["id", "product_tmpl_id"]].rename(
        columns={"id": "product_id"}
    )

    df = lines.merge(variant_to_template, on="product_id", how="left")

    df = df.merge(
        orders[["id", "partner_id", "date_order", "origin"]],
        left_on="order_id", right_on="id", how="left", suffixes=("", "_order")
    )

    df["date_key"] = df["date_order"].dt.strftime("%Y%m%d").astype(int)
    df["spend"] = df["product_qty"] * df["price_unit"]

    df = df.rename(columns={
        "id": "purchase_line_id",
        "order_id": "purchase_order_id",
        "partner_id": "supplier_id",
        "product_tmpl_id": "product_id_fk",
    })

    df = df[[
        "purchase_line_id", "purchase_order_id", "origin",
        "supplier_id", "product_id_fk", "date_key",
        "product_qty", "price_unit", "spend", "lead_time_days"
    ]].rename(columns={"product_id_fk": "product_id"})

    write_gold(df, "FactPurchases")
    return df


def build_fact_inventory(moves: pd.DataFrame, variants: pd.DataFrame, locations: pd.DataFrame):
    print("\n── FactInventory")

    variant_to_template = variants[["id", "product_tmpl_id"]].rename(
        columns={"id": "product_id"}
    )

    df = moves.merge(variant_to_template, on="product_id", how="left")

    # Resolve warehouse via the DESTINATION location.
    # Rationale: for a delivery, dest = Customers (no warehouse) but source = WH/Stock;
    # for a receipt, dest = WH/Stock. To capture "which warehouse this move affects"
    # consistently, we attach warehouse_id from whichever location (source or dest)
    # actually belongs to a warehouse, preferring the destination first.
    loc_wh = locations[["id", "warehouse_id"]].rename(columns={"id": "location_dest_id"})
    df = df.merge(loc_wh, on="location_dest_id", how="left")

    # Fallback: if destination location has no warehouse (e.g. shipping to Customers),
    # use the source location's warehouse instead (e.g. outbound from WH/Stock).
    loc_wh_src = locations[["id", "warehouse_id"]].rename(
        columns={"id": "location_id", "warehouse_id": "warehouse_id_src"}
    )
    df = df.merge(loc_wh_src, on="location_id", how="left")
    df["warehouse_id"] = df["warehouse_id"].fillna(df["warehouse_id_src"])
    df = df.drop(columns=["warehouse_id_src"])

    df["date_key"] = df["date"].dt.strftime("%Y%m%d").astype(int)

    df = df.rename(columns={
        "id": "move_id",
        "product_tmpl_id": "product_id_fk",
        "product_uom_qty": "quantity",
    })

    df = df[[
        "move_id", "reference", "product_id_fk", "location_id",
        "location_dest_id", "warehouse_id", "date_key", "quantity",
        "state", "is_completed"
    ]].rename(columns={"product_id_fk": "product_id"})

    write_gold(df, "FactInventory")
    return df


# ─── MAIN ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("  CeylonLeaf Gold Layer — Star Schema Build")
    print(f"  Run time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # Load Silver sources
    partners = read_silver("res_partner")
    templates = read_silver("product_template")
    variants = read_silver("product_product")
    warehouses = read_silver("stock_warehouse")
    locations = read_silver("stock_location")
    sale_orders = read_silver("sale_order")
    sale_lines = read_silver("sale_order_line")
    purchase_orders = read_silver("purchase_order")
    purchase_lines = read_silver("purchase_order_line")
    moves = read_silver("stock_move")

    # Dimensions
    build_dim_date()
    build_dim_customer(partners)
    build_dim_supplier(partners)
    build_dim_product(templates)
    build_dim_warehouse(warehouses)

    # Facts
    build_fact_sales(sale_orders, sale_lines, variants)
    build_fact_purchases(purchase_orders, purchase_lines, variants)
    build_fact_inventory(moves, variants, locations)

    print("\n" + "=" * 60)
    print("  ✅ Gold layer complete.")
    print("  → Star schema ready in ../data/gold/")
    print("  → Connect Power BI Desktop here next")
    print("=" * 60)