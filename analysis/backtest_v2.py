import sqlite3
import random
from collections import Counter


DB_PATH="database/dlt_lab.db"



def get_data():

    conn=sqlite3.connect(DB_PATH)

    cursor=conn.cursor()

    cursor.execute("""
    SELECT
    issue,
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



# =========================
# 根据历史生成模型号码
# =========================

def model_generate(history):


    front_counter=Counter()

    back_counter=Counter()


    for row in history:

        front_counter.update(row[1:6])

        back_counter.update(row[6:8])


    front_pool=[

        n for n,c in front_counter.most_common(20)

    ]


    back_pool=[

        n for n,c in back_counter.most_common(8)

    ]



    result=[]


    # 5组单式

    for i in range(5):

        front=set(
            random.sample(front_pool,5)
        )

        back=set(
            random.sample(back_pool,2)
        )


        result.append(
            (
                front,
                back
            )
        )


    return result



# =========================
# 比较结果
# =========================

def compare(pick,real):


    front_hit=len(
        pick[0] &
        set(real[1:6])
    )


    back_hit=len(
        pick[1] &
        set(real[6:8])
    )


    return front_hit,back_hit



# =========================
# 等级
# =========================

def level(f,b):


    if f==5 and b==2:
        return "5+2"

    if f==5 and b==1:
        return "5+1"

    if f==5:
        return "5+0"

    if f==4 and b==2:
        return "4+2"

    if f==4 and b==1:
        return "4+1"

    if f==3 and b==2:
        return "3+2"

    return None



def run():


    rows=get_data()


    stat=Counter()


    total_front=0

    total_back=0


    best=[]


    test=len(rows)-50



    for i in range(50,len(rows)):


        history=rows[:i]


        real=rows[i]


        picks=model_generate(history)



        best_hit=(0,0)


        for p in picks:


            f,b=compare(
                p,
                real
            )


            total_front+=f

            total_back+=b


            if (
                f+b >
                best_hit[0]+best_hit[1]
            ):

                best_hit=(f,b)



            lv=level(f,b)

            if lv:

                stat[lv]+=1



        best.append(
            (
                real[0],
                best_hit
            )
        )



    print("="*60)

    print(
        "DLT-LAB 历史回测 V2.0"
    )

    print(
        "均衡模型"
    )

    print("="*60)


    print()

    print(
        "测试期数:",
        test
    )


    print()

    print(
        "命中统计:"
    )


    for k,v in stat.items():

        print(
            k,
            ":",
            v
        )


    print()

    print(
        "平均前区命中:",
        round(
            total_front/(test*5),
            2
        )
    )


    print(
        "平均后区命中:",
        round(
            total_back/(test*5),
            2
        )
    )


    print()

    print(
        "最佳表现:"
    )

    for x in best[-5:]:

        print(
            x
        )



if __name__=="__main__":

    run()