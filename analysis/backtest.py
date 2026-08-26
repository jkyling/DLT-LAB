import sqlite3
import random
from collections import Counter


DB_PATH="database/dlt_lab.db"



def get_data():

    conn=sqlite3.connect(DB_PATH)

    cursor=conn.cursor()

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
    ORDER BY id ASC
    """)

    rows=cursor.fetchall()

    conn.close()

    return rows



# 简化版模型
# 使用开奖之前的数据产生号码

def generate_pick(history):


    front=[]

    back=[]


    fc=Counter()

    bc=Counter()


    for row in history:

        fc.update(row[:5])

        bc.update(row[5:])



    front_pool=[

        x[0]

        for x in fc.most_common(20)

    ]


    back_pool=[

        x[0]

        for x in bc.most_common(8)

    ]



    front=random.sample(
        front_pool,
        5
    )


    back=random.sample(
        back_pool,
        2
    )


    return set(front),set(back)



def hit_level(front_hit,back_hit):


    if front_hit==5 and back_hit==2:

        return "一等奖"


    if front_hit==5:

        return "二等奖级"


    if front_hit==4:

        return "三等奖级"


    if front_hit==3:

        return "四等奖级"


    return None



def run():


    rows=get_data()


    result=Counter()


    front_total=0

    back_total=0



    for i in range(50,len(rows)):


        history=rows[:i]


        real=rows[i]


        pick_front,pick_back=generate_pick(history)



        real_front=set(real[:5])

        real_back=set(real[5:])



        fh=len(
            pick_front & real_front
        )


        bh=len(
            pick_back & real_back
        )



        front_total+=fh

        back_total+=bh



        level=hit_level(
            fh,bh
        )


        if level:

            result[level]+=1



    print("="*50)

    print("DLT-LAB 历史回测 V1.0")

    print("="*50)


    print()

    print(
        "测试期数:",
        len(rows)-50
    )


    print()


    print("命中统计:")


    for k,v in result.items():

        print(
            k,
            ":",
            v
        )


    print()

    print(
        "平均前区命中:",
        round(
            front_total/(len(rows)-50),
            2
        )
    )


    print(
        "平均后区命中:",
        round(
            back_total/(len(rows)-50),
            2
        )
    )



if __name__=="__main__":

    run()