"""Warehouse tool.
  python warehouse.py                          list failed orders
  python warehouse.py count SKU NUMBER NAME    save a shelf count
"""
import sqlite3
import sys

from place_order import ORDERS

db = sqlite3.connect("inventory.db", timeout=10)
db.execute(ORDERS)
db.execute("""CREATE TABLE IF NOT EXISTS stock_adjustments (
    sku TEXT, old_quantity INTEGER, new_quantity INTEGER, staff TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

if len(sys.argv) == 5 and sys.argv[1] == "count" and sys.argv[3].isdigit():
    sku, new, staff = sys.argv[2].strip().upper(), int(sys.argv[3]), sys.argv[4]
    with db:
        db.execute("BEGIN IMMEDIATE")
        found = db.execute("SELECT quantity FROM products WHERE sku=?", (sku,)).fetchone()
        if not found:
            sys.exit(f"Unknown SKU {sku}. Escalate to the owner.")
        db.execute("UPDATE products SET quantity=? WHERE sku=?", (new, sku))
        db.execute("INSERT INTO stock_adjustments (sku,old_quantity,new_quantity,staff) VALUES (?,?,?,?)",
                   (sku, found[0], new, staff))
    print(f"Saved: {sku} changed from {found[0]} to {new} by {staff}")
elif len(sys.argv) == 1:
    rows = db.execute("SELECT order_id,buyer,sku,quantity,reason FROM orders WHERE status='SYNC_FAILED'").fetchall()
    print(f"{len(rows)} SYNC FAILED order(s)")
    for order_id, buyer, sku, qty, reason in rows:
        print(f"  {order_id} | {buyer} | SKU {sku} | wanted {qty} | {reason}")
else:
    print(__doc__)
db.close()
