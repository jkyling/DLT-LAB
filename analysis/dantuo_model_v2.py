import sqlite3
import random
from collections import Counter


DB_PATH = "database/dlt_lab.db"


# ==========================
# 数据读取
# ==========================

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



# ==========================
# 号码评分
# ==========================

def calculate_score():

    rows = get_data()


    front_all = []
    back_all = []

    recent_front=[]
    recent_back=[]


    for i,row in enumerate(rows):

        front_all.extend(row[:5])
        back_all.extend(row[5:])


        if i < 50:
            recent_front.extend(row[:5])
            recent_back.extend(row[5:])


    front_count=Counter(front_all)
    back_count=Counter(back_all)

    recent_front_count=Counter(recent_front)
    recent_back_count=Counter(recent_back)



    # 前区评分

    front_score={}


    for num in range(1,36):

        history=front_count[num]

        recent=recent_front_count[num]


        score = (
            history*0.4
            +
            recent*0.2
        )


        front_score[num]=score



    # 后区评分

    back_score={}


    for num in range(1,13):

        score=(

            back_count[num]*0.5

            +

            recent_back_count[num]*0.2

        )


        back_score[num]=score



    return front_score,back_score



# ==========================
# 生成单组
# ==========================

def create_single(front_rank,back_rank):


    pool=[x[0] for x in front_rank[:20]]

    front=random.sample(pool,5)

    front.sort()


    back_pool=[x[0] for x in back_rank[:8]]

    back=random.sample(back_pool,2)

    back.sort()


    return front,back



# ==========================
# 胆拖方案
# ==========================

def create_dantuo(front_rank,back_rank):


    front_pool=[x[0] for x in front_rank[:20]]

    dan=random.sample(front_pool[:8],4)


    tuo_pool=list(
        set(front_pool)-set(dan)
    )


    tuo=random.sample(tuo_pool,5)


    dan.sort()

    tuo.sort()



    back_pool=[x[0] for x in back_rank[:8]]


    back_dan=random.sample(
        back_pool[:3],
        1
    )


    back_tuo=random.sample(
        list(set(back_pool)-set(back_dan)),
        2
    )


    back_dan.sort()

    back_tuo.sort()


    return dan,tuo,back_dan,back_tuo



# ==========================
# 主程序
# ==========================

def main():


    front_score,back_score=calculate_score()


    front_rank=sorted(
        front_score.items(),
        key=lambda x:x[1],
        reverse=True
    )


    back_rank=sorted(
        back_score.items(),
        key=lambda x:x[1],
        reverse=True
    )



    print("="*60)

    print("DLT-LAB 智能推荐模型 V2.0")

    print("均衡型")

    print("="*60)



    print()

    print("【5组15元追加胆拖方案】")



    for i in range(5):

        dan,tuo,bd,bt=create_dantuo(
            front_rank,
            back_rank
        )


        print()

        print("方案",i+1)

        print(
            "前区胆:",
            " ".join(f"{x:02d}" for x in dan)
        )

        print(
            "前区拖:",
            " ".join(f"{x:02d}" for x in tuo)
        )

        print(
            "后区胆:",
            " ".join(f"{x:02d}" for x in bd)
        )

        print(
            "后区拖:",
            " ".join(f"{x:02d}" for x in bt)
        )



    print()

    print("【5组单式参考】")



    for i in range(5):

        front,back=create_single(
            front_rank,
            back_rank
        )


        print()

        print(
            f"第{i+1}组:",
            " ".join(
                f"{x:02d}" for x in front
            ),
            "+",
            " ".join(
                f"{x:02d}" for x in back
            )
        )



if __name__=="__main__":

    main()