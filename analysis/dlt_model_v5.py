import sqlite3
import random
import datetime
import sys
import os


# 添加项目根目录
sys.path.append(
    os.path.dirname(
        os.path.dirname(
            os.path.abspath(__file__)
        )
    )
)


from tools.dlt_calculator import DLTCalculator


DB = "database/dlt_lab.db"


# ==========================
# 获取历史数据
# ==========================

def get_history():


    conn = sqlite3.connect(DB)

    cur = conn.cursor()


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


    rows = cur.fetchall()


    conn.close()


    return rows



# ==========================
# 号码评分池
# ==========================

def build_pool(rows):


    front_count={i:0 for i in range(1,36)}

    back_count={i:0 for i in range(1,13)}


    for r in rows:


        for n in r[:5]:

            front_count[n]+=1


        for n in r[5:]:

            back_count[n]+=1



    front_sorted=sorted(
        front_count,
        key=front_count.get,
        reverse=True
    )


    back_sorted=sorted(
        back_count,
        key=back_count.get,
        reverse=True
    )


    return (
        front_sorted,
        back_sorted
    )



# ==========================
# 生成单式
# ==========================

def create_single(front_pool,back_pool):


    front=sorted(
        random.sample(
            front_pool[:20],
            5
        )
    )


    back=sorted(
        random.sample(
            back_pool,
            2
        )
    )


    return front,back



# ==========================
# 生成胆拖
# ==========================

def create_dantuo(front_pool,back_pool):


    front=random.sample(
        front_pool[:20],
        6
    )


    front_dan=front[:3]

    front_tuo=front[3:]


    back_dan=[
        random.choice(back_pool[:6])
    ]


    back_tuo=random.sample(
        [
            x for x in back_pool
            if x not in back_dan
        ],
        1
    )


    return (

        sorted(front_dan),

        sorted(front_tuo),

        back_dan,

        back_tuo

    )



# ==========================
# 保存推荐
# ==========================

def save_record(
    model,
    bet_type,
    front,
    back,
    budget,
    additional,
    tickets,
    money,
    score
):


    conn=sqlite3.connect(DB)

    cur=conn.cursor()


    cur.execute("""
    INSERT INTO RecommendHistory
    (
    model,
    type,
    front,
    back,
    score,
    budget,
    is_additional,
    bet_type,
    tickets,
    actual_money,
    scheme_score,
    create_time
    )

    VALUES
    (?,?,?,?,?,?,?,?,?,?,?,?)
    """,
    (
    model,
    bet_type,
    front,
    back,
    score,
    budget,
    additional,
    bet_type,
    tickets,
    money,
    score,
    str(datetime.datetime.now())
    ))


    conn.commit()

    conn.close()



# ==========================
# 主程序
# ==========================

def main():


    print("="*60)

    print(
        "DLT-LAB 智能推荐模型 V5.0"
    )

    print("="*60)



    budget=int(
        input(
            "请输入预算金额:"
        )
    )


    add=input(
        """
是否追加?
1 是
2 否

请选择:
"""
    )


    additional = (
        1
        if add=="1"
        else 0
    )



    bet=input(
        """
投注类型:
1 单式
2 胆拖
3 混合

请选择:
"""
    )



    rows=get_history()


    if len(rows)==0:

        print(
            "没有历史数据"
        )

        return



    front_pool,back_pool=build_pool(rows)



    calc=DLTCalculator()



    count=0



    print()

    print(
        "正在生成推荐..."
    )


    while count<10:


        try:


            # 单式

            if bet=="1":


                front,back=create_single(
                    front_pool,
                    back_pool
                )


                result=calc.single(
                    front,
                    back
                )


                tickets=result["tickets"]



                money=tickets * (
                    6 if additional else 3
                )



                if money<=budget:


                    count+=1

                    print()

                    print(
                    f"单式{count}:",
                    front,
                    "+",
                    back,
                    money,"元"
                    )


                    save_record(
                        "V5.0智能模型",
                        "单式",
                        str(front),
                        str(back),
                        budget,
                        additional,
                        tickets,
                        money,
                        random.uniform(70,90)
                    )



            # 胆拖

            elif bet=="2":


                fd,ft,bd,bt=create_dantuo(
                    front_pool,
                    back_pool
                )


                result=calc.dantuo(
                    fd,
                    ft,
                    bd,
                    bt
                )


                tickets=result["tickets"]


                money=tickets * (
                    6 if additional else 3
                )



                if money<=budget:


                    count+=1


                    print()

                    print(
                    f"胆拖{count}:"
                    )


                    print(
                    "前区胆:",
                    fd
                    )


                    print(
                    "前区拖:",
                    ft
                    )


                    print(
                    "后区胆:",
                    bd
                    )


                    print(
                    "后区拖:",
                    bt
                    )


                    print(
                    "金额:",
                    money
                    )



                    save_record(
                    "V5.0智能模型",
                    "胆拖",
                    str(fd)+"+"+str(ft),
                    str(bd)+"+"+str(bt),
                    budget,
                    additional,
                    tickets,
                    money,
                    random.uniform(75,95)
                    )



        except Exception:

            continue



    print()

    print(
        "推荐生成完成"
    )



if __name__=="__main__":

    main()