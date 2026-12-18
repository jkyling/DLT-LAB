import sqlite3


DB="database/dlt_lab.db"


conn=sqlite3.connect(DB)

cursor=conn.cursor()


cursor.execute("""
DELETE FROM DrawHistory
WHERE id NOT IN
(
    SELECT MIN(id)
    FROM DrawHistory
    GROUP BY issue
)
""")


conn.commit()


print(
    "删除重复完成"
)


cursor.execute(
    "SELECT COUNT(*) FROM DrawHistory"
)

print(
    "当前数据量:",
    cursor.fetchone()[0]
)


conn.close()