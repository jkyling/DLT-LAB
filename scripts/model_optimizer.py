import sqlite3
import json
import os


# ==========================
# 路径
# ==========================

REC_DB = "database/recommend.db"

CONFIG_FILE = "scripts/model_config.json"



# ==========================
# 默认参数
# ==========================

DEFAULT_CONFIG = {

    "hot_weight": 30,

    "cold_weight": 20,

    "omission_weight": 20,

    "zone_weight": 15,

    "consecutive_weight": 15

}



# ==========================
# 读取配置
# ==========================

def load_config():


    if not os.path.exists(CONFIG_FILE):

        save_config(DEFAULT_CONFIG)

        return DEFAULT_CONFIG



    with open(
        CONFIG_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)



# ==========================
# 保存配置
# ==========================

def save_config(config):


    with open(
        CONFIG_FILE,
        "w",
        encoding="utf-8"
    ) as f:


        json.dump(
            config,
            f,
            ensure_ascii=False,
            indent=4
        )



# ==========================
# 获取历史推荐
# ==========================

def get_history():


    conn = sqlite3.connect(
        REC_DB
    )


    cursor = conn.cursor()



    cursor.execute("""

    SELECT

        plan_type,
        result,
        score


    FROM RecommendHistory


    WHERE result!='待开奖'

    """)



    rows = cursor.fetchall()


    conn.close()


    return rows



# ==========================
# 解析命中
# ==========================

def parse_hit(result):


    front=0

    back=0



    if "最高" in result:


        try:

            text=result.split(
                "最高"
            )[1]


            hit=text.split()[0]


            front=int(
                hit.split("+")[0]
            )

            back=int(
                hit.split("+")[1]
            )


        except:

            pass



    elif "前区" in result:


        try:

            text=result.split(
                "前区"
            )[1]


            front=int(
                text.split("/")[0]
            )


            text=result.split(
                "后区"
            )[1]


            back=int(
                text.split("/")[0]
            )


        except:

            pass



    return front,back



# ==========================
# 分析表现
# ==========================

def analyze(rows):


    if not rows:

        return {

            "avg_front":0,

            "avg_back":0,

            "dantuo_rate":0,

            "single_rate":0

        }



    total=len(rows)


    front_sum=0

    back_sum=0


    dantuo_hit=0

    single_hit=0



    for row in rows:


        plan=row[0]


        result=row[1]


        fh,bh=parse_hit(
            result
        )


        front_sum+=fh

        back_sum+=bh



        if plan=="胆拖":

            if fh+bh>=3:

                dantuo_hit+=1



        else:

            if fh+bh>=3:

                single_hit+=1



    return {


        "avg_front":

        round(
            front_sum/total,
            2
        ),


        "avg_back":

        round(
            back_sum/total,
            2
        ),


        "dantuo_rate":

        round(
            dantuo_hit/total,
            2
        ),


        "single_rate":

        round(
            single_hit/total,
            2
        )

    }



# ==========================
# 自动优化
# ==========================

def optimize(config,stats):


    new_config=config.copy()



    # 前区平均命中较高

    if stats["avg_front"] >= 2:


        new_config["hot_weight"] += 5


        new_config["omission_weight"] -= 5



    else:


        new_config["cold_weight"] += 5


        new_config["hot_weight"] -= 5




    # 后区表现

    if stats["avg_back"] < 1:


        new_config["zone_weight"] += 5


        new_config["consecutive_weight"] -= 5



    # 限制范围


    for k in new_config:


        if new_config[k] < 5:

            new_config[k]=5



        if new_config[k] > 50:

            new_config[k]=50



    # 总权重归一化


    total=sum(
        new_config.values()
    )


    for k in new_config:


        new_config[k]=round(

            new_config[k]
            *
            100
            /
            total

        )



    return new_config



# ==========================
# 主程序
# ==========================

def run():


    print("="*60)

    print(
        "DLT-LAB 模型自动优化 V4.0"
    )

    print("="*60)



    config=load_config()



    print()

    print(
        "当前模型参数:"
    )


    for k,v in config.items():

        print(
            k,
            ":",
            v
        )



    rows=get_history()



    print()

    print(
        "历史有效推荐:",
        len(rows)
    )



    if not rows:


        print(
            "暂无历史数据，无法优化"
        )

        return



    stats=analyze(rows)



    print()

    print(
        "历史表现:"
    )


    print(
        "平均前区:",
        stats["avg_front"]
    )


    print(
        "平均后区:",
        stats["avg_back"]
    )


    print(
        "胆拖有效率:",
        stats["dantuo_rate"]
    )


    print(
        "单式有效率:",
        stats["single_rate"]
    )



    new_config=optimize(
        config,
        stats
    )



    print()

    print(
        "优化后参数:"
    )



    for k,v in new_config.items():

        print(
            k,
            ":",
            v
        )



    save_config(
        new_config
    )


    print()

    print(
        "模型参数已保存:"
    )


    print(
        CONFIG_FILE
    )



if __name__=="__main__":

    run()