"""Order endpoint: POST /orders {"order_id","buyer","sku","quantity"}"""
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_PATH = "inventory.db"

ORDERS = """CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    buyer TEXT NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('CONFIRMED','SYNC_FAILED')),
    reason TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)"""


def place_order(order_id, buyer, sku, quantity, db_path=None):
    db = sqlite3.connect(db_path or DB_PATH, timeout=10, isolation_level=None)
    try:
        db.execute(ORDERS)
        db.execute("BEGIN IMMEDIATE")  # one writer at a time
        seen = db.execute("SELECT status, reason FROM orders WHERE order_id=?", (order_id,)).fetchone()
        if seen:  # same order sent twice: do not deduct again
            db.execute("COMMIT")
            return {"order_id": order_id, "status": seen[0], "reason": seen[1], "repeat": True}
        # Check and deduct in one statement, so stock cannot go below zero
        done = db.execute("UPDATE products SET quantity = quantity - ? WHERE sku=? AND quantity >= ?",
                          (quantity, sku, quantity)).rowcount
        status, reason = ("CONFIRMED", None) if done else ("SYNC_FAILED", None)
        if not done:
            found = db.execute("SELECT quantity FROM products WHERE sku=?", (sku,)).fetchone()
            reason = f"Not enough stock: {found[0]} left" if found else "Unknown SKU"
        db.execute("INSERT INTO orders (order_id,buyer,sku,quantity,status,reason) VALUES (?,?,?,?,?,?)",
                   (order_id, buyer, sku, quantity, status, reason))
        db.execute("COMMIT")
        return {"order_id": order_id, "status": status, "reason": reason}
    finally:
        db.close()  # an uncommitted transaction is rolled back


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/orders":
            return self.reply(404, {"error": "Not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            order_id, buyer = str(body["order_id"]), str(body["buyer"])
            sku, quantity = str(body["sku"]).strip().upper(), body["quantity"]
            if type(quantity) is not int or quantity <= 0 or not order_id:
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return self.reply(400, {"error": "Need order_id, buyer, sku and a positive whole quantity"})
        result = place_order(order_id, buyer, sku, quantity)
        self.reply(200 if result["status"] == "CONFIRMED" else 409, result)

    def reply(self, code, data):
        payload = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    print("Listening on http://127.0.0.1:8000/orders")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
