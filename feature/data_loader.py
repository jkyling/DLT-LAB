"""
DLT-LAB V5.0

Feature Data Loader

负责从数据库读取开奖历史
"""


import sqlite3
import os



BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)


DB_PATH = os.path.join(
    BASE_DIR,
    "database",
    "dlt_lab.db"
)



def load_history(limit=None):

    conn = sqlite3.connect(DB_PATH)

    cursor = conn.cursor()


    sql = """
    SELECT
        front1,
        front2,
        front3,
        front4,
        front5,
        back1,
        back2

    FROM DrawHistory

    ORDER BY id DESC
    """


    if limit:
        sql += f" LIMIT {limit}"


    cursor.execute(sql)


    rows = cursor.fetchall()


    conn.close()


    history = []


    for row in rows:

        history.append({

            "front":[
                row[0],
                row[1],
                row[2],
                row[3],
                row[4]
            ],

            "back":[
                row[5],
                row[6]
            ]

        })


    return history