import os
import sqlite3
from datetime import date, datetime

DB_PATH = os.environ.get("GURTHUPETTU_DB", "gurthupettu.db")

def connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def init_db():
    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                transaction_type TEXT NOT NULL CHECK(transaction_type IN ('credit', 'payment')),
                created_at TEXT NOT NULL
            )
        """)

def add_transaction(customer_name, amount, transaction_type):
    if transaction_type not in ("credit", "payment"):
        raise ValueError("Transaction type must be credit or payment.")
    with connect() as con:
        con.execute(
            "INSERT INTO transactions (customer_name, amount, transaction_type, created_at) VALUES (?, ?, ?, ?)",
            (customer_name.strip(), float(amount), transaction_type, datetime.now().isoformat(timespec="seconds"))
        )

def get_customers():
    with connect() as con:
        rows = con.execute("""
            SELECT customer_name,
              SUM(CASE WHEN transaction_type='credit' THEN amount ELSE -amount END) AS balance
            FROM transactions GROUP BY customer_name ORDER BY customer_name
        """).fetchall()
    return [{"name": row["customer_name"], "balance": max(0.0, float(row["balance"] or 0))} for row in rows]

def get_balance(customer_name):
    with connect() as con:
        row = con.execute("""
            SELECT COALESCE(SUM(CASE WHEN transaction_type='credit' THEN amount ELSE -amount END), 0) AS balance
            FROM transactions WHERE lower(customer_name)=lower(?)
        """, (customer_name,)).fetchone()
    return max(0.0, float(row["balance"] or 0))

def get_transactions(limit=100):
    with connect() as con:
        rows = con.execute("""
            SELECT customer_name AS Customer, amount AS Amount,
                   transaction_type AS Type, created_at AS Date
            FROM transactions ORDER BY id DESC LIMIT ?
        """, (limit,)).fetchall()
    return [dict(row) for row in rows]

def get_summary():
    today = date.today().isoformat()
    with connect() as con:
        rows = con.execute("""
            SELECT transaction_type, COALESCE(SUM(amount), 0) AS total
            FROM transactions WHERE substr(created_at, 1, 10)=?
            GROUP BY transaction_type
        """, (today,)).fetchall()
    totals = {row["transaction_type"]: float(row["total"]) for row in rows}
    outstanding = sum(customer["balance"] for customer in get_customers())
    return {
        "credit": totals.get("credit", 0.0),
        "payments": totals.get("payment", 0.0),
        "outstanding": outstanding
    }
