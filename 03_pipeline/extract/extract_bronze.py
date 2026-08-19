"""
CeylonLeaf Tea Industries (Pvt) Ltd
Phase 4 — Bronze Layer Extraction
"""

import pandas as pd
from sqlalchemy import create_engine
from datetime import datetime
from pathlib import Path

# ─── CONFIGURATION ────────────────────────────────────────────────────────────
PG_HOST = "localhost"
PG_PORT = 5432
PG_DB   = "ceylonleaf_erp"
PG_USER = "odoo"
PG_PASS = "odoo123"

BRONZE_ROOT = Path("../data/bronze")
EXTRACT_DATE = datetime.now().strftime("%Y%m%d")

TABLES = {
    "res_partner": """
        SELECT id, name, email, phone, city, country_id,
               customer_rank, supplier_rank, create_date, write_date
        FROM res_partner
        WHERE name LIKE '[CLF]%%'
    """,
    "product_template": """
        SELECT id, name->>'en_US' AS name, categ_id, list_price,
               type, is_storable, uom_id, create_date, write_date
        FROM product_template
        WHERE name->>'en_US' LIKE '[CLF]%%'
    """,
    "product_product": """
        SELECT pp.id, pp.product_tmpl_id, pt.name->>'en_US' AS name,
            (SELECT value::numeric FROM jsonb_each_text(pp.standard_price) LIMIT 1) AS standard_price,
            pp.create_date
        FROM product_product pp
        JOIN product_template pt ON pt.id = pp.product_tmpl_id
        WHERE pt.name->>'en_US' LIKE '[CLF]%%'
    """,
    "product_category": """
        SELECT id, name, parent_id
        FROM product_category
        WHERE name LIKE '[CLF]%%'
    """,
    "sale_order": """
        SELECT id, name, client_order_ref, partner_id, warehouse_id,
               date_order, state, amount_total, create_date, write_date
        FROM sale_order
        WHERE client_order_ref LIKE 'CLF-SO-%%'
    """,
    "sale_order_line": """
        SELECT sol.id, sol.order_id, sol.product_id, sol.product_uom_qty,
               sol.price_unit, sol.price_subtotal, sol.price_total
        FROM sale_order_line sol
        JOIN sale_order so ON so.id = sol.order_id
        WHERE so.client_order_ref LIKE 'CLF-SO-%%'
    """,
    "purchase_order": """
        SELECT id, name, origin, partner_id, date_order, date_approve,
               state, amount_total, create_date, write_date
        FROM purchase_order
        WHERE origin LIKE 'CLF-PO-%%'
    """,
    "purchase_order_line": """
        SELECT pol.id, pol.order_id, pol.product_id, pol.product_qty,
               pol.price_unit, pol.price_subtotal, pol.date_planned
        FROM purchase_order_line pol
        JOIN purchase_order po ON po.id = pol.order_id
        WHERE po.origin LIKE 'CLF-PO-%%'
    """,
    "stock_warehouse": """
        SELECT id, name, code, lot_stock_id
        FROM stock_warehouse
    """,
    "stock_move": """
        SELECT sm.id, sm.reference, sm.product_id, sm.product_uom_qty,
               sm.location_id, sm.location_dest_id, sm.state,
               sm.date, sm.create_date
        FROM stock_move sm
    """,
    "stock_location": """
        SELECT id, name, complete_name, usage, warehouse_id
        FROM stock_location
    """,
}


def get_engine():
    url = f"postgresql+psycopg2://{PG_USER}:{PG_PASS}@{PG_HOST}:{PG_PORT}/{PG_DB}"
    return create_engine(url)


def extract_table(engine, table_name, query):
    print(f"  Extracting {table_name}...", end=" ")
    df = pd.read_sql(query, engine)

    out_dir = BRONZE_ROOT / table_name
    out_dir.mkdir(parents=True, exist_ok=True)

    out_path = out_dir / f"{table_name}_{EXTRACT_DATE}.parquet"
    df.to_parquet(out_path, index=False, engine="pyarrow")

    print(f"{len(df)} rows → {out_path}")
    return len(df)


def write_summary_csv(counts: dict):
    summary_path = BRONZE_ROOT / f"_extraction_summary_{EXTRACT_DATE}.csv"
    pd.DataFrame(
        [{"table": t, "row_count": c, "extract_date": EXTRACT_DATE} for t, c in counts.items()]
    ).to_csv(summary_path, index=False)
    print(f"\nSummary written → {summary_path}")


if __name__ == "__main__":
    print("=" * 60)
    print("  CeylonLeaf Bronze Layer Extraction")
    print(f"  Snapshot date: {EXTRACT_DATE}")
    print("=" * 60)

    engine = get_engine()
    counts = {}

    for table_name, query in TABLES.items():
        counts[table_name] = extract_table(engine, table_name, query)

    write_summary_csv(counts)

    print("\n" + "=" * 60)
    print("  ✅ Bronze extraction complete.")
    print(f"  Total tables: {len(TABLES)}")
    print(f"  Total rows:   {sum(counts.values())}")
    print("=" * 60)