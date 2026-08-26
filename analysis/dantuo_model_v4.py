import sqlite3
import json
import random
import os


DB="database/dlt_lab.db"

CONFIG="scripts/model_config.json"



# ==========================
# 读取模型参数
# ==========================

def load_config():

    if not os.path.exists(CONFIG):

        return {

            "hot_weight":30,
            "cold_weight":20,
            "omission_weight":20,
            "zone_weight":15,
            "consecutive_weight":15

        }


    with open(
        CONFIG,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)



# ==========================
# 获取历史数据
# ==========================

def get_history():

    conn=sqlite3.connect(DB)

    cur=conn.cursor()


    cur.execute("""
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

    LIMIT 100
    """)


    rows=cur.fetchall()


    conn.close()


    return rows



# ==========================
# 热号统计
# ==========================

def hot_numbers(rows):


    count={i:0 for i in range(1,36)}


    for r in rows:

        for n in r[:5]:

            count[n]+=1


    return sorted(
        count,
        key=count.get,
        reverse=True
    )



# ==========================
# 冷号统计
# ==========================

def cold_numbers(rows):


    hot=hot_numbers(rows)


    return list(
        reversed(hot)
    )



# ==========================
# 遗漏简单计算
# ==========================

def omission_numbers(rows):


    result=[]


    last=[]


    for r in rows:

        last+=list(r[:5])


    for n in range(1,36):

        miss=0


        for x in last:

            if x==n:

                break

            miss+=1


        result.append(
            (
                n,
                miss
            )
        )


    result.sort(
        key=lambda x:x[1],
        reverse=True
    )


    return [
        x[0]
        for x in result
    ]



# ==========================
# 生成前区
# ==========================

def generate_front(rows,config):


    hot=hot_numbers(rows)

    cold=cold_numbers(rows)

    omission=omission_numbers(rows)



    pool=[]



    pool += hot[:10] * (
        config["hot_weight"]
    )


    pool += cold[:10] * (
        config["cold_weight"]
    )


    pool += omission[:10] * (
        config["omission_weight"]
    )



    result=set()



    while len(result)<5:

        result.add(
            random.choice(pool)
        )



    return sorted(result)



# ==========================
# 后区
# ==========================

def generate_back():

    return sorted(
        random.sample(
            range(1,13),
            2
        )
    )



# ==========================
# 胆拖生成
# ==========================

def generate_dantuo(rows,config):


    front=generate_front(
        rows,
        config
    )


    # 选择2个胆

    dan=random.sample(
        front,
        2
    )


    tuo=[
        x
        for x in front
        if x not in dan
    ]


    return (

        sorted(dan),

        sorted(tuo),

        generate_back()

    )



# ==========================
# 单式
# ==========================

def generate_single(rows,config):


    return (

        generate_front(
            rows,
            config
        ),

        generate_back()

    )



# ==========================
# 主程序
# ==========================

def run():


    print("="*60)

    print(
        "DLT-LAB 推荐模型 V4.0"
    )

    print("="*60)



    config=load_config()


    print()

    print(
        "当前模型权重:"
    )


    for k,v in config.items():

        print(
            k,
            ":",
            v
        )



    rows=get_history()


    if len(rows)<20:

        print(
            "历史数据不足"
        )

        return



    print()

    print(
        "生成5组胆拖"
    )



    for i in range(5):


        dan,tuo,back=generate_dantuo(
            rows,
            config
        )


        print()

        print(
            f"胆拖{i+1}:"
        )

        print(
            "胆:",
            dan
        )


        print(
            "拖:",
            tuo
        )


        print(
            "后区:",
            back
        )



    print()

    print(
        "生成5组单式"
    )



    for i in range(5):


        front,back=generate_single(
            rows,
            config
        )


        print()

        print(
            f"单式{i+1}:"
        )


        print(
            front,
            "+",
            back
        )



if __name__=="__main__":

    run()