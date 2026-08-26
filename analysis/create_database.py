import sqlite3
import os


# 获取项目根目录
base_dir = os.path.dirname(os.path.dirname(__file__))

# 数据库路径
db_path = os.path.join(
    base_dir,
    "database",
    "dlt_lab.db"
)


# 创建数据库连接
conn = sqlite3.connect(db_path)

cursor = conn.cursor()


# 创建开奖历史表
cursor.execute("""
CREATE TABLE IF NOT EXISTS DrawHistory (

    id INTEGER PRIMARY KEY AUTOINCREMENT,

    issue TEXT NOT NULL,

    draw_date TEXT,

    front1 INTEGER,
    front2 INTEGER,
    front3 INTEGER,
    front4 INTEGER,
    front5 INTEGER,

    back1 INTEGER,
    back2 INTEGER

)
""")


conn.commit()
conn.close()


print("DLT Lab数据库创建成功！")
print(db_path)