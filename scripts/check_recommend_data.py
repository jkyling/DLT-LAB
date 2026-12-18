import sqlite3


conn = sqlite3.connect(
    "database/recommend.db"
)

cursor = conn.cursor()


cursor.execute("""
SELECT
id,
model,
plan_type,
front,
back,
score,
result

FROM RecommendHistory

ORDER BY id DESC
LIMIT 20
""")


rows = cursor.fetchall()


print("="*60)
print("最近推荐记录")
print("="*60)


for r in rows:

    print()

    print("ID:",r[0])
    print("模型:",r[1])
    print("类型:",r[2])
    print("前区:",r[3])
    print("后区:",r[4])
    print("评分:",r[5])
    print("结果:",r[6])


conn.close()