import sqlite3


DB_PATH="database/dlt_lab.db"



def get_data():

    conn=sqlite3.connect(DB_PATH)

    cursor=conn.cursor()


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


    rows=cursor.fetchall()


    conn.close()

    return rows



def count_serial(nums):


    nums=sorted(nums)


    max_len=1

    current=1


    for i in range(1,len(nums)):

        if nums[i]==nums[i-1]+1:

            current+=1

            max_len=max(
                max_len,
                current
            )

        else:

            current=1


    return max_len



def analyze():


    rows=get_data()


    result={

        0:0,
        2:0,
        3:0,
        4:0,
        5:0

    }


    for row in rows:


        length=count_serial(row)


        if length>=5:

            result[5]+=1

        elif length>=4:

            result[4]+=1

        elif length>=3:

            result[3]+=1

        elif length>=2:

            result[2]+=1

        else:

            result[0]+=1



    print("="*50)

    print("大乐透500期连号分析")

    print("="*50)


    print()

    print("无连号:",
          result[0],
          "期")


    print("二连号:",
          result[2],
          "期")


    print("三连号:",
          result[3],
          "期")


    print("四连号:",
          result[4],
          "期")


    print("五连号:",
          result[5],
          "期")



if __name__=="__main__":

    analyze()