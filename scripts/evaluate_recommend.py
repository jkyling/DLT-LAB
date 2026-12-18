import sqlite3


REC_DB = "database/recommend.db"



# ==========================
# 获取待开奖推荐
# ==========================

def get_pending():

    conn = sqlite3.connect(REC_DB)

    cursor = conn.cursor()


    cursor.execute("""
    SELECT
        id,
        model,
        plan_type,
        front,
        back,
        score

    FROM RecommendHistory

    WHERE result='待开奖'

    ORDER BY id
    """)


    rows = cursor.fetchall()

    conn.close()

    return rows



# ==========================
# 命中计算
# ==========================

def calculate_hit(
        front_pick,
        back_pick,
        front_real,
        back_real
):

    front_hit = len(
        set(front_pick)
        &
        set(front_real)
    )


    back_hit = len(
        set(back_pick)
        &
        set(back_real)
    )


    return front_hit, back_hit



# ==========================
# 奖级判断
# ==========================

def get_level(front, back):


    if front == 5 and back == 2:
        return "一等奖"

    elif front == 5 and back == 1:
        return "二等奖"

    elif front == 5 and back == 0:
        return "三等奖"

    elif front == 4 and back == 2:
        return "四等奖"

    elif front == 4 and back == 1:
        return "五等奖"

    elif front == 3 and back == 2:
        return "六等奖"

    elif front == 3 and back == 1:
        return "七等奖"

    elif front == 2 and back == 2:
        return "八等奖"

    else:
        return "未中奖"



# ==========================
# 更新数据库
# ==========================

def update_result(
        record_id,
        result
):

    conn = sqlite3.connect(REC_DB)

    cursor = conn.cursor()


    cursor.execute("""
    UPDATE RecommendHistory

    SET result=?

    WHERE id=?

    """,
    (
        result,
        record_id
    ))


    conn.commit()

    conn.close()



# ==========================
# 输入开奖信息
# ==========================

def input_draw():


    print()


    # 期号输入

    while True:


        issue = input(
            "请输入开奖期号(例如26081): "
        ).strip()



        if not issue.isdigit():

            print(
                "错误：期号必须是数字"
            )

            continue



        if len(issue) != 5:

            print(
                "错误：期号必须5位，例如26081"
            )

            continue



        break



    # 开奖号码

    while True:


        numbers=input(
            "请输入开奖号码(前5+后2，共7个数字): "
        ).strip()



        try:

            nums=[
                int(x)
                for x in numbers.split()
            ]

        except:

            print(
                "错误：请输入数字"
            )

            continue



        if len(nums)!=7:

            print(
                "错误：必须输入7个号码"
            )

            continue



        front=nums[:5]

        back=nums[5:]



        # 前区范围

        if not all(
            1 <= x <= 35
            for x in front
        ):

            print(
                "错误：前区范围1-35"
            )

            continue



        # 后区范围

        if not all(
            1 <= x <= 12
            for x in back
        ):

            print(
                "错误：后区范围1-12"
            )

            continue



        # 前区重复

        if len(set(front)) != 5:

            print(
                "错误：前区号码不能重复"
            )

            continue



        # 后区重复

        if len(set(back)) != 2:

            print(
                "错误：后区号码不能重复"
            )

            continue



        break



    return issue, front, back




# ==========================
# 主程序
# ==========================

def run():


    print("="*60)

    print(
        "DLT-LAB 推荐结果评估 V3.1"
    )

    print("="*60)



    records=get_pending()



    if not records:


        print()

        print(
            "没有待开奖推荐"
        )

        return



    print()

    print(
        "待评估推荐数量:",
        len(records)
    )



    issue, real_front, real_back = input_draw()



    print()

    print(
        "开奖期号:",
        issue
    )


    print(
        "开奖号码:",
        real_front,
        "+",
        real_back
    )



    print()


    for row in records:


        record_id=row[0]


        front_pick=[
            int(x)
            for x in row[3].split()
        ]


        back_pick=[
            int(x)
            for x in row[4].split()
        ]



        fh,bh=calculate_hit(
            front_pick,
            back_pick,
            real_front,
            real_back
        )



        level=get_level(
            fh,
            bh
        )



        result=(

            f"{level} "

            f"前区{fh}/5 "

            f"后区{bh}/2"

        )



        update_result(
            record_id,
            result
        )



        print("-"*40)

        print(
            "推荐ID:",
            record_id
        )


        print(
            "类型:",
            row[2]
        )


        print(
            "号码:",
            row[3],
            "+",
            row[4]
        )


        print(
            "评分:",
            row[5]
        )


        print(
            "结果:",
            result
        )



    print()

    print(
        "全部推荐评估完成"
    )



if __name__=="__main__":

    run()