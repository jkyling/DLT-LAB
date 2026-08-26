import sqlite3
import random
from datetime import datetime
from collections import Counter


# ==========================
# 数据库路径
# ==========================

DLT_DB = "database/dlt_lab.db"

REC_DB = "database/recommend.db"



# ==========================
# 获取历史数据
# ==========================

def get_history():

    conn = sqlite3.connect(DLT_DB)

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
# 号码统计
# ==========================

def number_statistics(rows):


    front_counter = Counter()

    back_counter = Counter()


    for row in rows:

        front_counter.update(row[:5])

        back_counter.update(row[5:7])


    return front_counter, back_counter



# ==========================
# 生成前区胆拖
# ==========================

def create_dantuo(front_counter):


    hot = [
        x[0]
        for x in front_counter.most_common(20)
    ]


    cold = [
        x
        for x in range(1,36)
        if x not in hot
    ]


    # 胆4个

    dan = sorted(
        random.sample(hot,4)
    )


    # 拖5个

    tuo_pool=list(
        set(hot+cold)-set(dan)
    )


    tuo=sorted(
        random.sample(tuo_pool,5)
    )


    return dan,tuo



# ==========================
# 生成后区胆拖
# ==========================

def create_back(back_counter):


    hot=[
        x[0]
        for x in back_counter.most_common(8)
    ]


    if len(hot)<3:

        hot=list(range(1,13))


    dan=random.sample(
        hot,
        1
    )


    tuo_pool=list(
        set(range(1,13))-set(dan)
    )


    tuo=random.sample(
        tuo_pool,
        2
    )


    return sorted(dan),sorted(tuo)



# ==========================
# 简易评分
# ==========================

def score(front):


    rows=get_history()


    counter=Counter()


    for row in rows:

        counter.update(row[:5])


    value=0


    for n in front:

        value += counter[n]


    result=min(
        round(value/10,1),
        100
    )


    return result



# ==========================
# 生成单式
# ==========================

def create_single(front_counter,back_counter):


    front_pool=[
        x[0]
        for x in front_counter.most_common(25)
    ]


    back_pool=[
        x[0]
        for x in back_counter.most_common(10)
    ]


    front=sorted(
        random.sample(front_pool,5)
    )


    back=sorted(
        random.sample(back_pool,2)
    )


    return front,back



# ==========================
# 保存推荐
# ==========================

def save_record(
        model,
        plan_type,
        front,
        back,
        score_value
):


    conn=sqlite3.connect(
        REC_DB
    )

    cursor=conn.cursor()


    cursor.execute("""
    INSERT INTO RecommendHistory
    (
    create_time,
    model,
    plan_type,
    front,
    back,
    score,
    result
    )

    VALUES
    (?,?,?,?,?,?,?)
    """,
    (
        datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        ),

        model,

        plan_type,

        " ".join(
            f"{x:02d}"
            for x in front
        ),

        " ".join(
            f"{x:02d}"
            for x in back
        ),

        score_value,

        "待开奖"
    ))


    conn.commit()

    conn.close()



# ==========================
# 主程序
# ==========================

def run():


    rows=get_history()


    front_counter,back_counter = (
        number_statistics(rows)
    )


    batch=datetime.now().strftime(
        "%Y%m%d"
    )


    print("="*60)

    print(
        "DLT-LAB 智能推荐 V3.0"
    )

    print(
        "均衡模型"
    )

    print("="*60)


    print()

    print(
        "推荐批次:",
        batch
    )


    print()


    print(
        "【5组15元追加胆拖】"
    )


    for i in range(5):


        dan,tuo=create_dantuo(
            front_counter
        )


        bdan,btuo=create_back(
            back_counter
        )


        s=score(
            dan+tuo
        )


        print()

        print(
            "方案",
            i+1
        )

        print(
            "前区胆:",
            dan
        )

        print(
            "前区拖:",
            tuo
        )

        print(
            "后区胆:",
            bdan
        )

        print(
            "后区拖:",
            btuo
        )

        print(
            "评分:",
            s
        )


        save_record(
            "V3.0均衡型",
            "胆拖",
            dan+tuo,
            bdan+btuo,
            s
        )


    print()

    print(
        "【5组单式推荐】"
    )


    for i in range(5):


        front,back=create_single(
            front_counter,
            back_counter
        )


        s=score(front)


        print()

        print(
            f"第{i+1}组:",
            front,
            "+",
            back
        )


        print(
            "评分:",
            s
        )


        save_record(
            "V3.0均衡型",
            "单式",
            front,
            back,
            s
        )



    print()

    print(
        "推荐保存完成"
    )



if __name__=="__main__":

    run()