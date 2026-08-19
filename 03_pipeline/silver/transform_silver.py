"""
CeylonLeaf Tea Industries (Pvt) Ltd
Phase 4 — Silver Layer Transformation

Reads the LATEST Bronze snapshot for each table (auto-detected by file
modified time, not a hardcoded date), applies cleaning/transformation,
and writes clean Silver tables to data/silver/.

Silver responsibilities:
    - Correct data types (dates, numerics)
    - Null handling
    - Deduplication (safety net)
    - Business rule validation (qty > 0, price >= 0)
    - Derived fields (order_year, order_month, lead_time_days)
    - Join enrichment (category name on products, etc.)

Silver does NOT build the star schema — that's Gold's job.
Silver produces one clean, trustworthy table per Bronze source table.
"""

import pandas as pd
from pathlib import Path
from datetime import datetime

BRONZE_ROOT = Path("../data/bronze")
SILVER_ROOT = Path("../data/silver")


# ─── HELPERS ────────────────────────────────────────────────────────────────
def latest_snapshot(table_name: str) -> pd.DataFrame:
    """Auto-detect and load the most recently modified Bronze snapshot."""
    table_dir = BRONZE_ROOT / table_name
    files = list(table_dir.glob(f"{table_name}_*.parquet"))
    if not files:
        raise FileNotFoundError(f"No Bronze snapshots found for '{table_name}'")

    latest = max(files, key=lambda p: p.stat().st_mtime)
    print(f"  Reading {table_name} ← {latest.name}")
    return pd.read_parquet(latest)


def write_silver(df: pd.DataFrame, table_name: str):
    out_dir = SILVER_ROOT / table_name
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{table_name}.parquet"   # Silver overwrites — always "current clean state"
    df.to_parquet(out_path, index=False, engine="pyarrow")
    print(f"  → {len(df)} rows written to {out_path}")


# ─── TRANSFORMATIONS ─────────────────────────────────────────────────────────
def transform_partners():
    print("\n── res_partner")
    df = latest_snapshot("res_partner")

    df["email"] = df["email"].fillna("unknown@ceylonleaf.lk")
    df["city"] = df["city"].fillna("Unknown")
    df["is_customer"] = df["customer_rank"] > 0
    df["is_supplier"] = df["supplier_rank"] > 0
    df["create_date"] = pd.to_datetime(df["create_date"])

    df = df.drop_duplicates(subset="id")
    write_silver(df, "res_partner")
    return df


def transform_products(categories_df: pd.DataFrame):
    print("\n── product_template + product_product + product_category")

    templates = latest_snapshot("product_template")
    variants = latest_snapshot("product_product")

    # Business rule: price must be non-negative
    templates = templates[templates["list_price"] >= 0]

    # Enrich: attach category name
    cat_lookup = categories_df[["id", "name"]].rename(
        columns={"id": "categ_id", "name": "category_name"}
    )
    templates = templates.merge(cat_lookup, on="categ_id", how="left")
    templates["category_name"] = templates["category_name"].fillna("Uncategorized")

    # Merge cost price from variant level into template-level Silver table
    cost_lookup = variants[["product_tmpl_id", "standard_price"]].rename(
        columns={"product_tmpl_id": "id"}
    )
    templates = templates.merge(cost_lookup, on="id", how="left")

    # Derived: margin
    templates["margin"] = templates["list_price"] - templates["standard_price"]
    templates["margin_pct"] = (
        (templates["margin"] / templates["list_price"]).round(4) * 100
    )

    templates = templates.drop_duplicates(subset="id")
    write_silver(templates, "product_template")

    variants = variants.drop_duplicates(subset="id")
    write_silver(variants, "product_product")

    return templates, variants


def transform_categories():
    print("\n── product_category")
    df = latest_snapshot("product_category")
    df = df.drop_duplicates(subset="id")
    write_silver(df, "product_category")
    return df


def transform_sales():
    print("\n── sale_order + sale_order_line")

    orders = latest_snapshot("sale_order")
    lines = latest_snapshot("sale_order_line")

    # Type correction
    orders["date_order"] = pd.to_datetime(orders["date_order"])
    orders["order_year"] = orders["date_order"].dt.year
    orders["order_month"] = orders["date_order"].dt.month
    orders["order_quarter"] = orders["date_order"].dt.quarter

    # Business rule validation
    lines = lines[lines["product_uom_qty"] > 0]
    lines = lines[lines["price_unit"] >= 0]

    orders = orders.drop_duplicates(subset="id")
    lines = lines.drop_duplicates(subset="id")

    write_silver(orders, "sale_order")
    write_silver(lines, "sale_order_line")

    return orders, lines


def transform_purchases():
    print("\n── purchase_order + purchase_order_line")

    orders = latest_snapshot("purchase_order")
    lines = latest_snapshot("purchase_order_line")

    orders["date_order"] = pd.to_datetime(orders["date_order"])
    lines["date_planned"] = pd.to_datetime(lines["date_planned"])

    orders["order_year"] = orders["date_order"].dt.year
    orders["order_month"] = orders["date_order"].dt.month

    # Derived: lead time in days (order date -> planned delivery)
    # date_planned lives on the line, so compute at line level then take min per order
    lines = lines.merge(
        orders[["id", "date_order"]].rename(columns={"id": "order_id"}),
        on="order_id", how="left"
    )
    lines["lead_time_days"] = (lines["date_planned"] - lines["date_order"]).dt.days

    lines = lines[lines["product_qty"] > 0]
    lines = lines[lines["price_unit"] >= 0]

    orders = orders.drop_duplicates(subset="id")
    lines = lines.drop_duplicates(subset="id")

    write_silver(orders, "purchase_order")
    write_silver(lines, "purchase_order_line")

    return orders, lines


def transform_inventory():
    print("\n── stock_warehouse + stock_location + stock_move")

    warehouses = latest_snapshot("stock_warehouse")
    locations = latest_snapshot("stock_location")
    moves = latest_snapshot("stock_move")

    moves["date"] = pd.to_datetime(moves["date"])
    moves["move_year"] = moves["date"].dt.year
    moves["move_month"] = moves["date"].dt.month

    # Only keep completed/meaningful moves for analytics
    # (Silver keeps all states but flags which are usable for Gold facts)
    moves["is_completed"] = moves["state"] == "done"

    warehouses = warehouses.drop_duplicates(subset="id")
    locations = locations.drop_duplicates(subset="id")
    moves = moves.drop_duplicates(subset="id")

    write_silver(warehouses, "stock_warehouse")
    write_silver(locations, "stock_location")
    write_silver(moves, "stock_move")

    return warehouses, locations, moves


# ─── MAIN ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("  CeylonLeaf Silver Layer Transformation")
    print(f"  Run time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    categories_df = transform_categories()
    transform_partners()
    transform_products(categories_df)
    transform_sales()
    transform_purchases()
    transform_inventory()

    print("\n" + "=" * 60)
    print("  ✅ Silver transformation complete.")
    print("  → Data written to ../data/silver/")
    print("=" * 60)