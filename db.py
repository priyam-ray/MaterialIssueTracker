import sqlite3
conn = sqlite3.connect('material_issues.db')
cursor = conn.cursor()

# Add new column if it doesn't exist
try:
    cursor.execute("ALTER TABLE issues ADD COLUMN deleted INTEGER DEFAULT 0")
    print("✅ deleted column added with default value 0.")
except sqlite3.OperationalError:
    print("ℹ️ deleted column already exists. Skipping.")

conn.commit()
conn.close()
