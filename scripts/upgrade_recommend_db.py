import sqlite3


DB = "database/dlt_lab.db"


def upgrade():

    conn = sqlite3.connect(DB)

    cursor = conn.cursor()


    # 查询已有字段

    cursor.execute(
        "PRAGMA table_info(RecommendHistory)"
    )

    columns = [
        row[1]
        for row in cursor.fetchall()
    ]


    print("当前字段:")

    for c in columns:
        print("-", c)



    new_fields = {


        "budget":
        "INTEGER",


        "is_additional":
        "INTEGER",


        "bet_type":
        "TEXT",


        "tickets":
        "INTEGER",


        "actual_money":
        "INTEGER",


        "scheme_score":
        "REAL"


    }



    for field,datatype in new_fields.items():


        if field not in columns:


            sql=f"""

            ALTER TABLE RecommendHistory

            ADD COLUMN {field} {datatype}

            """


            cursor.execute(sql)


            print(
                "新增字段:",
                field
            )


        else:

            print(
                "已存在:",
                field
            )



    conn.commit()

    conn.close()


    print()

    print(
        "数据库升级完成"
    )



if __name__=="__main__":

    upgrade()