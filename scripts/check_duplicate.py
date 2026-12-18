import sqlite3


DB_PATH="database/dlt_lab.db"


conn=sqlite3.connect(DB_PATH)

cursor=conn.cursor()


cursor.execute("""
SELECT issue, COUNT(*)
FROM DrawHistory
GROUP BY issue
HAVING COUNT(*)>1
""")


rows=cursor.fetchall()


print("重复期号：")

for row in rows:
    print(
        row[0],
        "重复",
        row[1],
        "次"
    )


print()

print("重复数量:",
      len(rows))


conn.close()