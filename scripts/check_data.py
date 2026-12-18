import sqlite3

DB_PATH = "database/dlt_lab.db"

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

print("数据库位置：", DB_PATH)

# 查看表
cursor.execute("""
SELECT name 
FROM sqlite_master 
WHERE type='table'
""")

tables = cursor.fetchall()

print("\n数据库中的表：")
for t in tables:
    print("-", t[0])


# 查看记录数量
cursor.execute("""
SELECT COUNT(*) 
FROM DrawHistory
""")

count = cursor.fetchone()[0]

print("\nDrawHistory 数据数量：", count)


# 查看最近数据
cursor.execute("""
SELECT *
FROM DrawHistory
ORDER BY issue DESC
LIMIT 5
""")

rows = cursor.fetchall()

print("\n最近5期开奖：")

for row in rows:
    print(row)


conn.close()