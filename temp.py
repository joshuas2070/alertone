import sqlite3

conn = sqlite3.connect("users.db")
cursor = conn.cursor()
try:
    cursor.execute("ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'operator'")
    conn.commit()
    print("Kolom 'role' succesvol toegevoegd!")
except sqlite3.OperationalError:
    print("Kolom 'role' bestond waarschijnlijk al.")
conn.close()