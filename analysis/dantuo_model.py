import sqlite3
from collections import Counter


DB_PATH = "database/dlt_lab.db"



def get_data():

    conn = sqlite3.connect(DB_PATH)

    cursor = conn.cursor()

    cursor.execute("""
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
    """)

    rows = cursor.fetchall()

    conn.close()

    return rows



def calculate_score():


    rows = get_data()


    front_counter = Counter()

    back_counter = Counter()


    for row in rows:

        front_counter.update(row[:5])

        back_counter.update(row[5:])



    # 前区评分

    front_score={}


    for num in range(1,36):

        count=front_counter[num]


        front_score[num]=count



    # 后区评分

    back_score={}


    for num in range(1,13):

        back_score[num]=back_counter[num]



    return front_score,back_score



def generate():


    front_score,back_score = calculate_score()



    print("="*50)

    print("大乐透胆拖推荐模型 V1.0")

    print("="*50)



    print()


    # 前区排序

    front_rank=sorted(
        front_score.items(),
        key=lambda x:x[1],
        reverse=True
    )


    print("【前区综合评分】")


    for n,s in front_rank[:15]:

        print(
            f"{n:02d}",
            "评分:",
            s
        )



    print()


    # 取前3胆

    front_dan=[

        n for n,s in front_rank[:3]

    ]


    # 取4个拖

    front_tuo=[

        n for n,s in front_rank[3:7]

    ]



    print("==========推荐方案==========")

    print()


    print(
        "前区胆:",
        " ".join(
            f"{x:02d}"
            for x in front_dan
        )
    )


    print(
        "前区拖:",
        " ".join(
            f"{x:02d}"
            for x in front_tuo
        )
    )



    print()


    back_rank=sorted(
        back_score.items(),
        key=lambda x:x[1],
        reverse=True
    )


    back_dan=[

        n for n,s in back_rank[:1]

    ]


    back_tuo=[

        n for n,s in back_rank[1:3]

    ]



    print(
        "后区胆:",
        " ".join(
            f"{x:02d}"
            for x in back_dan
        )
    )


    print(
        "后区拖:",
        " ".join(
            f"{x:02d}"
            for x in back_tuo
        )
    )



if __name__=="__main__":

    generate()