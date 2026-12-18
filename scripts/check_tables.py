import sqlite3
import os

db_path = os.path.join(os.getcwd(), "database", "dlt_lab.db")
print("数据库位置：", db_path)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()

if not tables:
    print("数据库中没有任何表！")
else:
    print("数据库中的表：")
    for table in tables:
        print("-", table[0])

conn.close()