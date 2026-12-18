import sqlite3
import pandas as pd
from pathlib import Path

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent

# 文件路径
db_path = BASE_DIR / "database" / "dlt_lab.db"
csv_path = BASE_DIR / "data" / "dlt_history.csv"

# 读取CSV
df = pd.read_csv(csv_path)

# 连接数据库
conn = sqlite3.connect(db_path)

cursor = conn.cursor()

# 导入数据
for _, row in df.iterrows():
    cursor.execute(
    "SELECT issue FROM DrawHistory WHERE issue=?",
    (row["issue"],)
)

exists = cursor.fetchone()


if exists:

    print(
        "跳过重复期号:",
        row["issue"]
    )

else:
    
    cursor.execute("""
        INSERT INTO DrawHistory
        (issue, draw_date,
         front1, front2, front3, front4, front5,
         back1, back2)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        row["issue"],
        row["draw_date"],
        row["front1"],
        row["front2"],
        row["front3"],
        row["front4"],
        row["front5"],
        row["back1"],
        row["back2"]
    ))

conn.commit()

print(f"成功导入 {len(df)} 条数据！")

conn.close()