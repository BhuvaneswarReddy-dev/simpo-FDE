import os
import sqlite3
import tempfile
import threading
import unittest

from place_order import place_order


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, "t.db")
        self.sql("CREATE TABLE products (sku TEXT PRIMARY KEY, quantity INTEGER CHECK (quantity >= 0))")
        self.sql("INSERT INTO products VALUES ('A', 1)")

    def tearDown(self):
        self.folder.cleanup()

    def sql(self, statement):
        db = sqlite3.connect(self.path)
        with db:
            rows = db.execute(statement).fetchall()
        db.close()
        return rows

    def test_two_buyers_one_unit(self):
        gate, results = threading.Barrier(2), []

        def buy(order_id):
            gate.wait()
            results.append(place_order(order_id, "b", "A", 1, self.path)["status"])

        threads = [threading.Thread(target=buy, args=(i,)) for i in ("1", "2")]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(results), ["CONFIRMED", "SYNC_FAILED"])
        self.assertEqual(self.sql("SELECT quantity FROM products"), [(0,)])

    def test_repeated_order_deducts_once(self):
        self.sql("UPDATE products SET quantity=5")
        place_order("x", "b", "A", 2, self.path)
        place_order("x", "b", "A", 2, self.path)
        self.assertEqual(self.sql("SELECT quantity FROM products"), [(3,)])


if __name__ == "__main__":
    unittest.main()
