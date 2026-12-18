import sqlite3
from collections import Counter


REC_DB = "database/recommend.db"



# ==========================
# 获取推荐数据
# ==========================

def get_data():

    conn = sqlite3.connect(
        REC_DB
    )

    cursor = conn.cursor()


    cursor.execute("""
    SELECT
        id,
        model,
        plan_type,
        score,
        result

    FROM RecommendHistory

    ORDER BY id

    """)


    rows = cursor.fetchall()


    conn.close()


    return rows



# ==========================
# 解析结果
# ==========================

def parse_hit(result):


    front = 0

    back = 0


    if "前区" in result:


        try:

            part=result.split(
                "前区"
            )[1]


            front=int(
                part.split("/")[0]
            )


        except:

            pass



    if "后区" in result:


        try:

            part=result.split(
                "后区"
            )[1]


            back=int(
                part.split("/")[0]
            )


        except:

            pass



    # V3.2格式
    if "最高" in result:


        try:

            part=result.split(
                "最高"
            )[1]


            hit=part.split()[0]


            front=int(
                hit.split("+")[0]
            )


            back=int(
                hit.split("+")[1]
            )


        except:

            pass



    return front,back



# ==========================
# 等级统计
# ==========================

def level_count(rows):


    counter=Counter()


    for r in rows:


        result=r[4]


        if result:


            level=result.split()[0]

            counter[level]+=1



    return counter



# ==========================
# 主报告
# ==========================

def report():


    rows=get_data()



    if not rows:

        print(
            "暂无推荐数据"
        )

        return



    total=len(rows)



    dantuo=sum(
        1
        for r in rows
        if r[2]=="胆拖"
    )


    single=sum(
        1
        for r in rows
        if r[2]=="单式"
    )



    scores=[

        float(r[3])
        for r in rows

        if r[3]

    ]


    score_avg=round(
        sum(scores)/len(scores),
        2
    )



    hits=[]


    for r in rows:


        fh,bh=parse_hit(
            r[4]
        )


        hits.append(
            (
                fh,
                bh
            )
        )



    avg_front=round(

        sum(
            x[0]
            for x in hits
        )
        /
        total,

        2
    )


    avg_back=round(

        sum(
            x[1]
            for x in hits
        )
        /
        total,

        2
    )



    best=max(
        hits,
        key=lambda x:
        x[0]*10+x[1]
    )



    levels=level_count(
        rows
    )



    print("="*60)

    print(
        "DLT-LAB 模型表现报告 V3.2"
    )

    print("="*60)


    print()


    print(
        "模型:",
        rows[0][1]
    )


    print(
        "总推荐:",
        total
    )


    print(
        "胆拖:",
        dantuo
    )


    print(
        "单式:",
        single
    )


    print()


    print(
        "平均评分:",
        score_avg
    )


    print(
        "平均前区命中:",
        avg_front
    )


    print(
        "平均后区命中:",
        avg_back
    )


    print()


    print(
        "最高成绩:",
        f"{best[0]}+{best[1]}"
    )


    print()


    print(
        "奖级统计:"
    )


    for k,v in levels.items():

        print(
            k,
            ":",
            v,
            "次"
        )



    print()


    print(
        "评分区间分析:"
    )


    high=sum(

        1

        for r in rows

        if float(r[3])>=70

    )


    low=sum(

        1

        for r in rows

        if float(r[3])<50

    )


    print(
        "高评分(>=70):",
        high
    )


    print(
        "低评分(<50):",
        low
    )



    print()

    print(
        "报告完成"
    )



if __name__=="__main__":

    report()