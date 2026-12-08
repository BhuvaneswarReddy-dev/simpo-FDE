"""Import inventory_messy.csv into SQLite, giving every row exactly one outcome."""
import csv
import re
import sqlite3
from collections import defaultdict

WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}

SCHEMA = """
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS import_log;
CREATE TABLE products (
    sku TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    source_row INTEGER NOT NULL
);
CREATE TABLE import_log (
    row_no INTEGER PRIMARY KEY,
    raw_sku TEXT,
    raw_quantity TEXT,
    source TEXT,
    outcome TEXT NOT NULL CHECK (outcome IN ('unchanged','corrected','merged','rejected')),
    merged_into_sku TEXT,
    reason TEXT
);
"""


def parse_quantity(raw):
    """Return an int, or None if the value cannot be read safely."""
    text = raw.strip().lower()
    if text in WORDS:
        return WORDS[text]
    match = re.fullmatch(r"(-?\d+)(\s*pcs)?", text)
    return int(match.group(1)) if match else None


def reconcile(rows, db):
    # A re-import rebuilds stock from the CSV, which would put sold units back
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='orders'").fetchone() and \
            db.execute("SELECT 1 FROM orders WHERE status='CONFIRMED'").fetchone():
        raise RuntimeError("Import stopped: confirmed orders exist, re-importing would restore sold stock")
    db.executescript(SCHEMA)
    log = {}
    groups = defaultdict(list)

    for row_no, row in enumerate(rows, start=2):  # row 1 is the CSV header
        sku = row["sku"].strip().upper()  # stays text: 00124 != 124
        qty = parse_quantity(row["quantity"])
        if not sku:
            log[row_no] = ("rejected", None, "Missing SKU")
        elif qty is None:
            log[row_no] = ("rejected", None, f"Unreadable quantity: '{row['quantity']}'")
        elif qty < 0:
            log[row_no] = ("rejected", None, f"Negative stock: {qty}")
        else:
            groups[sku].append((row_no, row, qty))

    for sku, items in groups.items():
        # Newest record survives; stock is the LOWEST count, so we never oversell.
        row_no, row, qty = max(items, key=lambda i: (i[1]["updated_at"], i[1]["source"] == "desktop"))
        stock = min(i[2] for i in items)
        fixes = []
        if row["sku"] != sku:
            fixes.append("Cleaned SKU spacing/case")
        if row["quantity"] != str(qty):
            fixes.append(f"Quantity '{row['quantity']}' read as {qty}")
        if stock != qty:
            fixes.append(f"Sources disagree: kept lower count {stock}, check shelf")
        log[row_no] = ("corrected" if fixes else "unchanged", None, "; ".join(fixes))
        db.execute("INSERT INTO products VALUES (?,?,?,?)", (sku, row["name"], stock, row_no))
        for other_no, _, other_qty in items:
            if other_no != row_no:
                log[other_no] = ("merged", sku, f"Duplicate of row {row_no} (quantity {other_qty})")

    for row_no, row in enumerate(rows, start=2):
        db.execute("INSERT INTO import_log VALUES (?,?,?,?,?,?,?)",
                   (row_no, row["sku"], row["quantity"], row["source"], *log[row_no]))
    db.commit()
    return dict(db.execute("SELECT outcome, COUNT(*) FROM import_log GROUP BY outcome"))


if __name__ == "__main__":
    with open("inventory_messy.csv", newline="", encoding="utf-8") as f:
        data = list(csv.DictReader(f))
    connection = sqlite3.connect("inventory.db")
    counts = reconcile(data, connection)
    connection.close()
    for name in ("unchanged", "corrected", "merged", "rejected"):
        print(f"{name:10} {counts.get(name, 0)}")
    print(f"{'TOTAL':10} {sum(counts.values())} of {len(data)} rows")
