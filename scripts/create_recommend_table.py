import sqlite3


DB = "database/dlt_lab.db"


def create_table():

    conn = sqlite3.connect(DB)

    cursor = conn.cursor()


    cursor.execute("""
    CREATE TABLE IF NOT EXISTS RecommendHistory
    (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        model TEXT,

        type TEXT,

        front TEXT,

        back TEXT,

        score REAL,


        result TEXT,


        budget INTEGER,

        is_additional INTEGER,

        bet_type TEXT,

        tickets INTEGER,

        actual_money INTEGER,

        scheme_score REAL,


        create_time TEXT

    )
    """)


    conn.commit()

    conn.close()


    print(
        "RecommendHistory 创建完成"
    )


if __name__=="__main__":

    create_table()