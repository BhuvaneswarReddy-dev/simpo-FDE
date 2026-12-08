# Legacy inventory sync (Option 1)

Imports a messy 500-row inventory CSV into SQLite and takes orders without overselling. All data is mock.

## Run
Python 3.11+, no extra packages.

    python generate_inventory.py
    python reconcile_inventory.py
    python place_order.py        # window 1
    python demo.py               # window 2
    python -m unittest -v test_orders test_reconcile

To start over, delete `inventory.db` and run the import again.

## Import result
| Outcome | Rows |
|---|---|
| Imported unchanged | 296 |
| Corrected and imported | 104 |
| Merged | 40 |
| Rejected | 60 |
| **Total** | **500** |

SQL tables: `products`, `import_log` (one row per CSV row, with reason and merge link), `orders`.

    SELECT outcome, COUNT(*) FROM import_log GROUP BY outcome;
    SELECT * FROM import_log WHERE outcome IN ('merged','rejected');

## Rules
- SKUs are text (`00124` and `124` are different parts); spaces and case are cleaned.
- `10`, `10 pcs`, `ten` become 10. Missing SKU, negative or unreadable quantity is rejected.
- Duplicates: newest record survives with the LOWEST count, flagged for a shelf check.

## Limits
- The mock data only contains problems I planned for.
- No portal UI, login, staff alert or scheduled sync.
- Duplicate SKUs with different names are not flagged.
- Duplicates are matched on SKU only.

## Engineering & AI Log

**Tools.** Claude: wrote the code, tests and this README draft. Python `unittest`: tests. `demo.py`: calls the API. Git/GitHub: version control.

**AI contributions.** The CSV generator, quantity regex, SQL schema, stock-deducting `UPDATE`, HTTP endpoint and tests were AI-generated. I ran them on Windows and checked the counts and order records.

**Design decision.** SQLite, because it needs no server for a pilot. `BEGIN IMMEDIATE` plus `UPDATE ... WHERE quantity >= ?` makes check and deduct one step. Alternative considered: n8n for the webhook, dropped because it added a second system for the same job. PostgreSQL would suit several servers.

**Rejected code.** The first AI version of the import did this unconditionally:

    db.executescript(SCHEMA)   # DROP TABLE products, then reload from CSV

Re-running the import after sales put sold units back into stock while the orders stayed CONFIRMED.

**Hardest bug.** The one above, found in AI review, not by the first tests. Failing case: stock 5, sell 2, re-import, stock shows 5. Fix: the import now stops if confirmed orders exist. Verified by `test_reimport_cannot_restore_sold_stock`.

**My decisions.** I chose Option 1 and Python with SQLite. I ran each step on Windows and checked the output.
