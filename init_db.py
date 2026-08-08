import sqlite3
from werkzeug.security import generate_password_hash

conn = sqlite3.connect('material_issues.db')
c = conn.cursor()

# Create users table with department
c.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fullname TEXT NOT NULL,
    username TEXT UNIQUE NOT NULL,
    employee_id TEXT UNIQUE NOT NULL,
    department TEXT NOT NULL,
    password TEXT NOT NULL,
    role TEXT NOT NULL
)
''')

# Create issues table
c.execute('''
CREATE TABLE IF NOT EXISTS issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_date TEXT,
    material_desc TEXT,
    qty TEXT,
    unit TEXT,
    name TEXT,
    dept TEXT,
    location TEXT,
    return_date TEXT,
    remarks TEXT,
    username TEXT,
    issuer TEXT
)
''')

# Insert default admin
admin_password = generate_password_hash('admin123')
try:
    c.execute("""
        INSERT INTO users (fullname, username, employee_id, department, password, role)
        VALUES (?, ?, ?, ?, ?, ?)
    """, ("Admin", "admin", "1001", "AdminDept", admin_password, "admin"))
    print("✅ Default admin user created: username = admin")
except sqlite3.IntegrityError:
    print("ℹ️ Admin already exists")

conn.commit()
conn.close()
print("✅ Database initialized successfully.")
