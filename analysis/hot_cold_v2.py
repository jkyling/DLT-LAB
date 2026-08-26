import sqlite3
from collections import Counter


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
    front5,
    back1,
    back2

    FROM DrawHistory

    ORDER BY id DESC
    """)


    rows = cursor.fetchall()


    conn.close()

    return rows



def analyze():


    rows = get_data()


    print("="*50)
    print("大乐透500期冷热分析")
    print("="*50)


    front_numbers=[]

    back_numbers=[]


    for row in rows:

        front_numbers.extend(row[:5])

        back_numbers.extend(row[5:])



    front_count=Counter(front_numbers)

    back_count=Counter(back_numbers)



    print()

    print("【前区热号 TOP10】")


    for num,count in front_count.most_common(10):

        print(
            f"{num:02d}",
            "出现",
            count,
            "次"
        )


    print()

    print("【前区冷号 TOP10】")


    cold_front=sorted(
        front_count.items(),
        key=lambda x:x[1]
    )


    for num,count in cold_front[:10]:

        print(
            f"{num:02d}",
            "出现",
            count,
            "次"
        )



    print()

    print("【后区热号 TOP5】")


    for num,count in back_count.most_common(5):

        print(
            f"{num:02d}",
            "出现",
            count,
            "次"
        )



    print()

    print("【后区冷号 TOP5】")


    cold_back=sorted(
        back_count.items(),
        key=lambda x:x[1]
    )


    for num,count in cold_back[:5]:

        print(
            f"{num:02d}",
            "出现",
            count,
            "次"
        )



if __name__=="__main__":

    analyze()