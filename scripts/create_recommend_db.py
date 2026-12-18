import sqlite3


DB_PATH = "database/recommend.db"


conn = sqlite3.connect(DB_PATH)

cursor = conn.cursor()


cursor.execute("""
CREATE TABLE IF NOT EXISTS RecommendHistory
(
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    create_time TEXT,

    model TEXT,

    plan_type TEXT,

    front TEXT,

    back TEXT,

    score REAL,

    result TEXT

)
""")


conn.commit()

conn.close()


print("推荐数据库创建完成")