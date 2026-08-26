import sqlite3
from collections import Counter


DB_PATH = "database/dlt_lab.db"



# ======================
# 获取历史数据
# ======================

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



# ======================
# 热度评分
# ======================

def hot_score(numbers, rows):


    counter = Counter()


    for row in rows:

        counter.update(row[:5])


    score=0


    for n in numbers:

        score += counter[n]


    # 转换百分制

    return min(
        round(score/10,2),
        100
    )



# ======================
# 遗漏评分
# ======================

def omission_score(numbers,rows):


    score=0


    for n in numbers:


        miss=0


        for row in rows:

            if n in row[:5]:

                break

            miss+=1


        # 适中遗漏更高

        if 3 <= miss <= 20:

            score+=20

        elif miss <=30:

            score+=15

        else:

            score+=8



    return min(score,100)



# ======================
# 三区评分
# ======================

def zone_score(numbers):


    z1=z2=z3=0


    for n in numbers:

        if n<=12:

            z1+=1

        elif n<=24:

            z2+=1

        else:

            z3+=1



    # 理想结构

    patterns=[

        (1,2,2),

        (2,2,1),

        (2,1,2),

        (1,3,1)

    ]


    if (z1,z2,z3) in patterns:

        return 100


    return 70



# ======================
# 和值评分
# ======================

def sum_score(numbers):


    s=sum(numbers)


    if 70 <= s <=100:

        return 100

    elif 60<=s<=110:

        return 85

    else:

        return 60



# ======================
# 连号评分
# ======================

def serial_score(numbers):


    numbers=sorted(numbers)


    serial=0


    for i in range(4):

        if numbers[i+1]==numbers[i]+1:

            serial+=1



    if serial==1:

        return 100

    elif serial==2:

        return 90

    else:

        return 70



# ======================
# 综合评分
# ======================

def evaluate(front):


    rows=get_data()


    hot=hot_score(front,rows)

    miss=omission_score(front,rows)

    zone=zone_score(front)

    total=sum_score(front)

    serial=serial_score(front)



    final=(

        hot*0.30

        +

        miss*0.25

        +

        zone*0.20

        +

        total*0.15

        +

        serial*0.10

    )


    print("="*50)

    print("DLT-LAB 方案评分")

    print("="*50)


    print()

    print(
        "号码:",
        " ".join(
            f"{x:02d}"
            for x in sorted(front)
        )
    )


    print()

    print("热度评分:",hot)

    print("遗漏评分:",miss)

    print("三区评分:",zone)

    print("和值评分:",total)

    print("连号评分:",serial)


    print()

    print(
        "综合评分:",
        round(final,2)
    )



if __name__=="__main__":


    # 测试号码

    test=[8,17,22,29,33]


    evaluate(test)