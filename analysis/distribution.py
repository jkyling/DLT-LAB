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
    front5
    FROM DrawHistory
    ORDER BY id DESC
    """)

    rows = cursor.fetchall()

    conn.close()

    return rows



def analyze():

    rows = get_data()


    print("="*50)
    print("大乐透500期和值、区间、奇偶分析")
    print("="*50)


    sums=[]

    zone_counter=Counter()

    odd_even_counter=Counter()


    for row in rows:


        # 和值

        total=sum(row)

        sums.append(total)



        # 区间

        zone1=0
        zone2=0
        zone3=0


        for n in row:

            if 1 <= n <= 12:
                zone1+=1

            elif 13 <= n <= 24:
                zone2+=1

            else:
                zone3+=1


        zone_counter[
            f"{zone1}:{zone2}:{zone3}"
        ] += 1



        # 奇偶

        odd=sum(
            1 for n in row if n%2==1
        )

        even=5-odd


        odd_even_counter[
            f"{odd}:{even}"
        ] +=1



    print()


    print("【和值分析】")

    print(
        "最低和值:",
        min(sums)
    )

    print(
        "最高和值:",
        max(sums)
    )

    print(
        "平均和值:",
        round(sum(sums)/len(sums),2)
    )



    print()

    print("和值区间:")


    ranges={

        "50以下":0,
        "50-70":0,
        "70-90":0,
        "90-110":0,
        "110以上":0

    }


    for s in sums:

        if s<50:
            ranges["50以下"]+=1

        elif s<70:
            ranges["50-70"]+=1

        elif s<90:
            ranges["70-90"]+=1

        elif s<110:
            ranges["90-110"]+=1

        else:
            ranges["110以上"]+=1



    for k,v in ranges.items():

        print(
            k,
            ":",
            v,
            "期"
        )



    print()

    print("【三区比例 TOP10】")


    for k,v in zone_counter.most_common(10):

        print(
            k,
            ":",
            v,
            "期"
        )



    print()

    print("【奇偶比例】")


    for k,v in odd_even_counter.most_common():

        print(
            k,
            ":",
            v,
            "期"
        )



if __name__=="__main__":

    analyze()