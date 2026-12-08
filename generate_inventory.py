"""Generate a deliberately messy 500-row inventory CSV (mock data, repeatable)."""
import csv
import random
from datetime import date, timedelta

random.seed(42)
ITEMS = ["Hex Bolt", "Wood Screw", "Washer", "Hinge", "Anchor", "Drill Bit", "Clamp", "Nail Pack"]
SIZES = ["M4", "M6", "M8", "M10", "M12"]
WORDS = {5: "five", 10: "ten", 12: "twelve", 20: "twenty"}


def row(sku, qty, name=None, source=None):
    return {
        "sku": sku,
        "name": name or f"{random.choice(ITEMS)} {random.choice(SIZES)}",
        "quantity": qty,
        "source": source or random.choice(["desktop", "excel"]),
        "updated_at": (date(2026, 11, 1) + timedelta(days=random.randint(0, 29))).isoformat(),
    }


def good_qty():
    style = random.random()
    if style < 0.75:
        return str(random.randint(1, 200))
    if style < 0.90:
        return f"{random.randint(1, 200)} pcs"
    return random.choice(list(WORDS.values()))


# 400 distinct SKUs. 00124 and 124 are different parts: SKUs must stay text.
skus = ["00124", "124"] + [f"HW-{n:05d}" for n in range(1, 399)]
base = [row(s, good_qty()) for s in skus]

# 40 duplicates: same SKU and name from the other system, some with a different quantity
dupes = []
for original in random.sample(base, 40):
    other = "excel" if original["source"] == "desktop" else "desktop"
    qty = original["quantity"] if random.random() < 0.5 else good_qty()
    sku = f" {original['sku'].lower()} " if random.random() < 0.3 else original["sku"]
    dupes.append(row(sku, qty, original["name"], other))

negative = [row(f"NEG-{n:03d}", str(-random.randint(1, 20))) for n in range(20)]
no_sku = [row("", good_qty()) for _ in range(20)]
bad_qty = [row(f"BAD-{n:03d}", random.choice(["", "a few", "N/A", "10-12", "2.5"])) for n in range(20)]

rows = base + dupes + negative + no_sku + bad_qty
assert len(rows) == 500
random.shuffle(rows)

with open("inventory_messy.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print(f"Wrote {len(rows)} rows to inventory_messy.csv")