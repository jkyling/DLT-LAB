import sqlite3


DB="database/dlt_lab.db"


conn=sqlite3.connect(DB)

cursor=conn.cursor()


cursor.execute(
    "PRAGMA table_info(RecommendHistory)"
)


print(
    "RecommendHistory字段:"
)


for row in cursor.fetchall():

    print(
        row[1],
        row[2]
    )


conn.close()