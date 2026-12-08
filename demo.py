"""Run while place_order.py is running. Shows a normal order and a last-unit race."""
import json
import sqlite3
import threading
import time
import urllib.error
import urllib.request


def send(order_id, buyer, sku, quantity):
    data = json.dumps({"order_id": order_id, "buyer": buyer, "sku": sku, "quantity": quantity}).encode()
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/orders", data) as res:
            print(res.status, res.read().decode())
    except urllib.error.HTTPError as err:
        print(err.code, err.read().decode())


def query(sql, *args):
    db = sqlite3.connect("inventory.db")
    with db:
        rows = db.execute(sql, args).fetchall()
    db.close()
    return rows


run = str(int(time.time()))
normal, last = [r[0] for r in query("SELECT sku FROM products WHERE quantity >= 5 ORDER BY sku LIMIT 2")]

print(f"\n1) Normal order for {normal}")
print("before:", query("SELECT quantity FROM products WHERE sku=?", normal)[0][0])
send(f"{run}-1", "Buyer A", normal, 2)
print("after: ", query("SELECT quantity FROM products WHERE sku=?", normal)[0][0])

print(f"\n2) Two buyers, last unit of {last} (stock set to 1 for this demo)")
query("UPDATE products SET quantity=1 WHERE sku=?", last)
buyers = [threading.Thread(target=send, args=(f"{run}-{n}", f"Buyer {n}", last, 1)) for n in ("B", "C")]
for t in buyers:
    t.start()
for t in buyers:
    t.join()
print("stock left:", query("SELECT quantity FROM products WHERE sku=?", last)[0][0])

print("\n3) Order records in SQL")
for r in query("SELECT order_id,buyer,sku,quantity,status,reason FROM orders WHERE order_id LIKE ?", run + "%"):
    print(r)
