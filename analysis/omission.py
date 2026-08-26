import sqlite3
from collections import defaultdict


DB_PATH = "database/dlt_lab.db"



def get_data():

    conn = sqlite3.connect(DB_PATH)

    cursor = conn.cursor()

    cursor.execute("""
    SELECT
    front1,
    front2,
    front3,
    front4,
    front5
    FROM DrawHistory
    ORDER BY id DESC
    """)

    rows = cursor.fetchall()

    conn.close()

    return rows



def analyze_front():

    rows = get_data()


    print("="*50)
    print("大乐透前区遗漏分析")
    print("="*50)


    # 转换成开奖序列

    numbers = defaultdict(list)


    for index,row in enumerate(rows):

        for num in row:

            numbers[num].append(index)



    print()


    print("号码 当前遗漏 最大遗漏 出现次数")


    for num in range(1,36):


        history = numbers[num]


        if history:


            # 当前遗漏

            current = history[0]


            # 间隔统计

            gaps=[]


            for i in range(len(history)-1):

                gaps.append(
                    history[i+1]-history[i]-1
                )


            max_gap=max(gaps+[current])


            count=len(history)


        else:

            current=len(rows)

            max_gap=len(rows)

            count=0



        print(
            f"{num:02d}",
            f"{current:4d}",
            f"{max_gap:4d}",
            f"{count:4d}"
        )



if __name__=="__main__":

    analyze_front()