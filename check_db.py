import sqlite3

conn = sqlite3.connect('nexusops_chatops.db')
cursor = conn.cursor()

# List all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print("Tables:", [t[0] for t in tables])

# List incidents if table exists
if any('incident' in t[0].lower() for t in tables):
    cursor.execute("SELECT * FROM incidents ORDER BY created_at DESC LIMIT 1")
    incident = cursor.fetchone()
    print("\nLatest incident:", incident)
else:
    # Try to find any table with data
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM {table[0]}")
        count = cursor.fetchone()[0]
        print(f"Table {table[0]}: {count} records")

conn.close()
