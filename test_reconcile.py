import sqlite3
import unittest

from reconcile_inventory import parse_quantity, reconcile


def row(sku, qty, day="2026-11-01", source="excel"):
    return {"sku": sku, "name": "Part", "quantity": qty, "source": source, "updated_at": day}


class ReconcileTests(unittest.TestCase):
    def test_quantities(self):
        for raw in ("10", "10 pcs", "ten"):
            self.assertEqual(parse_quantity(raw), 10)
        for raw in ("", "a few", "10-12", "2.5"):
            self.assertIsNone(parse_quantity(raw))

    def test_leading_zero_skus_stay_separate(self):
        db = sqlite3.connect(":memory:")
        reconcile([row("00124", "1"), row("124", "2")], db)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM products").fetchone()[0], 2)

    def test_each_row_gets_one_outcome_and_merge_is_linked(self):
        db = sqlite3.connect(":memory:")
        counts = reconcile([row("A", "9"), row("a ", "4", "2026-11-02"), row("", "1"), row("B", "-1")], db)
        self.assertEqual(counts, {"corrected": 1, "merged": 1, "rejected": 2})
        self.assertEqual(db.execute("SELECT quantity FROM products").fetchone()[0], 4)
        self.assertEqual(db.execute("SELECT merged_into_sku FROM import_log WHERE outcome='merged'").fetchone()[0], "A")

    def test_reimport_cannot_restore_sold_stock(self):
        db = sqlite3.connect(":memory:")
        reconcile([row("A", "5")], db)
        db.execute("CREATE TABLE orders (status TEXT)")
        db.execute("INSERT INTO orders VALUES ('CONFIRMED')")
        db.execute("UPDATE products SET quantity=3")
        with self.assertRaises(RuntimeError):
            reconcile([row("A", "5")], db)
        self.assertEqual(db.execute("SELECT quantity FROM products").fetchone()[0], 3)


if __name__ == "__main__":
    unittest.main()
