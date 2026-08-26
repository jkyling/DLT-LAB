import sqlite3
from collections import Counter

DB_PATH = "database/dlt_lab.db"


def analyze_hot_cold(last_n=100):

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
        ORDER BY issue DESC
        LIMIT ?
    """, (last_n,))

    rows = cursor.fetchall()

    conn.close()


    if not rows:
        print("数据库没有开奖数据")
        return


    front_counter = Counter()
    back_counter = Counter()


    for row in rows:
        front_numbers = row[:5]
        back_numbers = row[5:]

        front_counter.update(front_numbers)
        back_counter.update(back_numbers)


    print("=" * 50)
    print(f"大乐透最近 {last_n} 期冷热统计")
    print("=" * 50)


    print("\n【前区热号 TOP10】")

    for num, count in front_counter.most_common(10):
        print(f"{num:02d}  出现 {count} 次")


    print("\n【前区冷号 TOP10】")

    cold_front = sorted(
        front_counter.items(),
        key=lambda x:x[1]
    )

    for num, count in cold_front[:10]:
        print(f"{num:02d}  出现 {count} 次")


    print("\n【后区热号 TOP10】")

    for num, count in back_counter.most_common(10):
        print(f"{num:02d}  出现 {count} 次")


    print("\n【后区冷号 TOP10】")

    cold_back = sorted(
        back_counter.items(),
        key=lambda x:x[1]
    )

    for num, count in cold_back[:10]:
        print(f"{num:02d}  出现 {count} 次")


if __name__ == "__main__":

    # 可以修改：
    # 20 最近20期
    # 50 最近50期
    # 100 最近100期

    analyze_hot_cold(20)