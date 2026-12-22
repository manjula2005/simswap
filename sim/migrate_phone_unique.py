"""
Fix existing duplicate/invalid phone entries so the UNIQUE index can be applied,
then create the index. Safe to run multiple times.
"""
import sqlite3, os

DB = os.path.join(os.path.dirname(__file__), "database", "app.db")
conn = sqlite3.connect(DB)

# Fix: demo@example.com shared phone with user@example.com — give it a distinct demo number
conn.execute("UPDATE users SET phone=? WHERE id=2 AND phone=?",
             ("+919999999998", "+919999999999"))

# Fix: user id=4 had a malformed phone '63' — replace with a placeholder valid number
conn.execute(
    "UPDATE users SET phone=? WHERE id=4 AND (phone='63' OR length(phone)<10)",
    ("+916300000004",)
)

conn.commit()

# Now create the unique index
cur = conn.cursor()
cur.execute(
    "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_users_phone_unique'"
)
if cur.fetchone():
    print("idx_users_phone_unique already exists.")
else:
    try:
        conn.execute("CREATE UNIQUE INDEX idx_users_phone_unique ON users(phone)")
        conn.commit()
        print("SUCCESS: idx_users_phone_unique created.")
    except Exception as exc:
        print(f"FAILED: {exc}")

# Show final state
rows = conn.execute("SELECT id, email, phone FROM users").fetchall()
print("\nCurrent users:")
for r in rows:
    print(f"  id={r[0]}  email={r[1]}  phone={r[2]}")

conn.close()
