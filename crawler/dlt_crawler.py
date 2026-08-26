import requests
import pandas as pd
import os
import time


SAVE_PATH = "data/dlt_history.csv"


URL = "https://webapi.sporttery.cn/gateway/lottery/getHistoryPageListV1.qry"


HEADERS = {

    "User-Agent":
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",

    "Referer":
    "https://www.lottery.gov.cn/historykj/history.jspx?_ltype=dlt",

    "Accept":
    "application/json, text/javascript, */*; q=0.01"

}



def get_page(page_no, page_size=50):


    params = {

        "gameNo":"85",

        "provinceId":"0",

        "pageSize":str(page_size),

        "isVerify":"1",

        "pageNo":str(page_no)

    }


    session = requests.Session()


    r = session.get(
        URL,
        params=params,
        headers=HEADERS,
        timeout=10
    )


    if r.status_code != 200:

        print(
            "第",
            page_no,
            "页失败:",
            r.status_code
        )

        return []


    try:

        data=r.json()

        return data["value"]["list"]


    except Exception:

        print(
            "第",
            page_no,
            "解析失败"
        )

        return []




def crawl_history(total=500):


    print("开始采集大乐透历史数据")


    all_data=[]


    pages = total // 50 + 1


    for page in range(1,pages+1):


        print(
            "正在获取第",
            page,
            "页"
        )


        rows=get_page(page,50)


        if not rows:

            break


        all_data.extend(rows)


        print(
            "累计:",
            len(all_data)
        )


        time.sleep(2)



    records=[]


    for item in all_data[:total]:


        nums=item["lotteryDrawResult"].split()


        records.append({

            "issue":
            item["lotteryDrawNum"],


            "draw_date":
            item["lotteryDrawTime"],


            "front1":int(nums[0]),
            "front2":int(nums[1]),
            "front3":int(nums[2]),
            "front4":int(nums[3]),
            "front5":int(nums[4]),

            "back1":int(nums[5]),
            "back2":int(nums[6])

        })


    os.makedirs(
        "data",
        exist_ok=True
    )


    df=pd.DataFrame(records)


    df.to_csv(
        SAVE_PATH,
        index=False,
        encoding="utf-8-sig"
    )


    print()
    print("================")
    print("完成")
    print("数据量:",len(df))
    print(SAVE_PATH)
    print("================")



if __name__=="__main__":

    crawl_history(500)