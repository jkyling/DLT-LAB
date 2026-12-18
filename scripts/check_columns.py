import sqlite3

conn = sqlite3.connect("database/dlt_lab.db")
cursor = conn.cursor()

cursor.execute("PRAGMA table_info(DrawHistory)")
columns = cursor.fetchall()

print("DrawHistory 表结构：")
for col in columns:
    print(col)

conn.close()