import sqlite3
import itertools


REC_DB = "database/recommend.db"



# ==========================
# 获取待开奖记录
# ==========================

def get_pending():


    conn = sqlite3.connect(
        REC_DB
    )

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
# 解析号码
# ==========================

def parse_numbers(text):

    return [
        int(x)
        for x in text.split()
    ]



# ==========================
# 单式评估
# ==========================

def evaluate_single(
        front,
        back,
        real_front,
        real_back
):


    fh=len(
        set(front)&set(real_front)
    )


    bh=len(
        set(back)&set(real_back)
    )


    return fh,bh



# ==========================
# 胆拖组合生成
# ==========================

def create_ticket_combinations(
        front,
        back
):


    # 前区

    front_dan=front[:4]

    front_tuo=front[4:]


    front_list=[]


    for item in itertools.combinations(
        front_tuo,
        1
    ):

        nums=sorted(
            front_dan+
            list(item)
        )

        front_list.append(nums)



    # 后区

    back_dan=back[:1]

    back_tuo=back[1:]


    back_list=[]


    for item in itertools.combinations(
        back_tuo,
        1
    ):

        nums=sorted(
            back_dan+
            list(item)
        )

        back_list.append(nums)



    tickets=[]


    for f in front_list:

        for b in back_list:

            tickets.append(
                (
                    f,
                    b
                )
            )


    return tickets



# ==========================
# 胆拖评估
# ==========================

def evaluate_dantuo(
        front,
        back,
        real_front,
        real_back
):


    tickets=create_ticket_combinations(
        front,
        back
    )


    max_front=0

    max_back=0

    best=""



    for ticket in tickets:


        fh=len(
            set(ticket[0])
            &
            set(real_front)
        )


        bh=len(
            set(ticket[1])
            &
            set(real_back)
        )


        if (
            fh+bh
            >
            max_front+max_back
        ):

            max_front=fh

            max_back=bh

            best=str(ticket)



    return (
        max_front,
        max_back,
        len(tickets),
        best
    )



# ==========================
# 奖级
# ==========================

def get_level(front,back):


    if front==5 and back==2:
        return "一等奖"

    if front==5 and back==1:
        return "二等奖"

    if front==5 and back==0:
        return "三等奖"

    if front==4 and back==2:
        return "四等奖"

    if front==4 and back==1:
        return "五等奖"

    if front==3 and back==2:
        return "六等奖"

    if front==3 and back==1:
        return "七等奖"

    if front==2 and back==2:
        return "八等奖"


    return "未中奖"



# ==========================
# 更新数据库
# ==========================

def update_result(
        record_id,
        result
):


    conn=sqlite3.connect(
        REC_DB
    )


    cursor=conn.cursor()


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
# 输入开奖
# ==========================

def input_draw():


    while True:


        issue=input(
            "请输入开奖期号(例如26081): "
        ).strip()


        if issue.isdigit() and len(issue)==5:

            break


        print(
            "期号错误"
        )



    while True:


        s=input(
            "请输入开奖号码(7个): "
        )


        nums=parse_numbers(s)



        if len(nums)!=7:

            print(
                "必须7个号码"
            )

            continue



        front=nums[:5]

        back=nums[5:]


        if len(set(front))!=5:

            print(
                "前区重复"
            )

            continue


        if len(set(back))!=2:

            print(
                "后区重复"
            )

            continue


        if not all(
            1<=x<=35
            for x in front
        ):

            print(
                "前区范围错误"
            )

            continue


        if not all(
            1<=x<=12
            for x in back
        ):

            print(
                "后区范围错误"
            )

            continue


        break



    return issue,front,back



# ==========================
# 主程序
# ==========================

def run():


    print("="*60)

    print(
        "DLT-LAB 胆拖真实评估 V3.2"
    )

    print("="*60)



    records=get_pending()



    if not records:


        print(
            "没有待开奖推荐"
        )

        return



    print(
        "待评估:",
        len(records)
    )


    issue,real_front,real_back=input_draw()



    print()

    print(
        "开奖:",
        real_front,
        "+",
        real_back
    )


    print()



    for row in records:


        rid=row[0]


        front=parse_numbers(
            row[3]
        )


        back=parse_numbers(
            row[4]
        )



        if row[2]=="胆拖":


            fh,bh,count,best=evaluate_dantuo(
                front,
                back,
                real_front,
                real_back
            )


            result=(

                f"{get_level(fh,bh)} "

                f"最高{fh}+{bh} "

                f"投注{count}注"

            )


        else:


            fh,bh=evaluate_single(
                front,
                back,
                real_front,
                real_back
            )


            result=(

                f"{get_level(fh,bh)} "

                f"{fh}+{bh}"

            )



        update_result(
            rid,
            result
        )



        print("-"*50)

        print(
            "ID:",
            rid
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
        "评估完成"
    )



if __name__=="__main__":

    run()