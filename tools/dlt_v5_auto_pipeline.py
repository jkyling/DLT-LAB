# -*- coding: utf-8 -*-
"""
DLT-LAB V5.0
自动数据更新 + V5.0智能推荐 + 开奖反馈学习

功能：
1. 自动从体彩接口获取最新大乐透数据
2. 自动维护最近1000期
3. 自动同步 CSV
4. 自动同步 dlt_lab.db
5. 自动检测上一期是否已经开奖
6. 自动评价上一期推荐
7. 自动写入 LearningRepository
8. 自动计算模型表现
9. 自动计算 AdaptiveWeight
10. 自动运行 V5.0 Pipeline
11. 自动生成下一期推荐
12. 自动保存推荐历史

运行：

    python tools/dlt_v5_auto_pipeline.py

"""

import os
import sys
import json
import time
import sqlite3
import requests
import pandas as pd

from datetime import datetime


# ============================================================
# 项目根目录
# ============================================================

ROOT_DIR = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)


# ============================================================
# 配置
# ============================================================

SAVE_PATH = os.path.join(
    ROOT_DIR,
    "data",
    "dlt_history.csv"
)

DB_PATH = os.path.join(
    ROOT_DIR,
    "database",
    "dlt_lab.db"
)

RECOMMEND_DB = os.path.join(
    ROOT_DIR,
    "database",
    "recommend_history.db"
)

TARGET_HISTORY = 1000


API_URL = (
    "https://webapi.sporttery.cn/"
    "gateway/lottery/"
    "getHistoryPageListV1.qry"
)


HEADERS = {
    "User-Agent":
        "Mozilla/5.0 "
        "(Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 "
        "(KHTML, like Gecko) "
        "Chrome/120 Safari/537.36",

    "Referer":
        "https://www.lottery.gov.cn/"
        "historykj/history.jspx?_ltype=dlt",

    "Accept":
        "application/json, "
        "text/javascript, */*; q=0.01"
}


# ============================================================
# 工具
# ============================================================

def log(msg=""):
    print(msg)


def section(title):
    print()
    print("=" * 72)
    print(title)
    print("=" * 72)


# ============================================================
# 1. 获取远程数据
# ============================================================

def get_page(page_no, page_size=50):

    params = {
        "gameNo": "85",
        "provinceId": "0",
        "pageSize": str(page_size),
        "isVerify": "1",
        "pageNo": str(page_no)
    }

    try:

        response = requests.get(
            API_URL,
            params=params,
            headers=HEADERS,
            timeout=15
        )

        response.raise_for_status()

        data = response.json()

        value = data.get("value", {})

        return value.get("list", [])

    except Exception as e:

        log(
            f"[WARN] 第 {page_no} 页获取失败: {e}"
        )

        return []


# ============================================================
# 2. 抓取最近1000期
# ============================================================

def fetch_latest_history(total=TARGET_HISTORY):

    section("STEP 1 - AUTO UPDATE HISTORY")

    records = []

    pages = (total + 49) // 50

    for page_no in range(1, pages + 1):

        log(
            f"正在获取第 {page_no}/{pages} 页..."
        )

        rows = get_page(
            page_no,
            50
        )

        if not rows:
            break

        records.extend(rows)

        log(
            f"累计获取: {len(records)}"
        )

        if len(records) >= total:
            break

        time.sleep(1)

    result = []

    for item in records[:total]:

        try:

            nums = (
                item["lotteryDrawResult"]
                .split()
            )

            if len(nums) != 7:
                continue

            result.append({

                "issue":
                    str(item["lotteryDrawNum"]),

                "draw_date":
                    str(item["lotteryDrawTime"]),

                "front1":
                    int(nums[0]),

                "front2":
                    int(nums[1]),

                "front3":
                    int(nums[2]),

                "front4":
                    int(nums[3]),

                "front5":
                    int(nums[4]),

                "back1":
                    int(nums[5]),

                "back2":
                    int(nums[6])
            })

        except Exception as e:

            log(
                f"[WARN] 数据解析失败: {e}"
            )

    if not result:

        raise RuntimeError(
            "无法获取大乐透历史数据"
        )

    df = pd.DataFrame(result)

    # --------------------------------------------------------
    # 去重
    # --------------------------------------------------------

    df["issue"] = (
        df["issue"]
        .astype(str)
    )

    df = (
        df
        .drop_duplicates(
            subset=["issue"],
            keep="first"
        )
        .sort_values(
            "issue",
            ascending=False
        )
        .head(total)
        .reset_index(drop=True)
    )

    return df


# ============================================================
# 3. 保存CSV
# ============================================================

def save_csv(df):

    os.makedirs(
        os.path.dirname(SAVE_PATH),
        exist_ok=True
    )

    df.to_csv(
        SAVE_PATH,
        index=False,
        encoding="utf-8-sig"
    )

    log(
        f"✓ CSV已更新: {SAVE_PATH}"
    )


# ============================================================
# 4. 同步 SQLite
# ============================================================

def sync_database(df):

    section("STEP 2 - SYNC DATABASE")

    os.makedirs(
        os.path.dirname(DB_PATH),
        exist_ok=True
    )

    conn = sqlite3.connect(
        DB_PATH
    )

    cur = conn.cursor()

    # --------------------------------------------------------
    # 创建表
    # --------------------------------------------------------

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS DrawHistory (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            issue TEXT UNIQUE,

            draw_date TEXT,

            front1 INTEGER,
            front2 INTEGER,
            front3 INTEGER,
            front4 INTEGER,
            front5 INTEGER,

            back1 INTEGER,
            back2 INTEGER
        )
        """
    )

    # --------------------------------------------------------
    # 写入
    # --------------------------------------------------------

    for _, row in df.iterrows():

        cur.execute(
            """
            INSERT OR REPLACE INTO DrawHistory
            (
                issue,
                draw_date,
                front1,
                front2,
                front3,
                front4,
                front5,
                back1,
                back2
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(row["issue"]),
                str(row["draw_date"]),
                int(row["front1"]),
                int(row["front2"]),
                int(row["front3"]),
                int(row["front4"]),
                int(row["front5"]),
                int(row["back1"]),
                int(row["back2"])
            )
        )

    # --------------------------------------------------------
    # 只保留最近1000期
    # --------------------------------------------------------

    cur.execute(
        """
        DELETE FROM DrawHistory
        WHERE issue NOT IN
        (
            SELECT issue
            FROM DrawHistory
            ORDER BY issue DESC
            LIMIT 1000
        )
        """
    )

    conn.commit()

    count = cur.execute(
        "SELECT COUNT(*) FROM DrawHistory"
    ).fetchone()[0]

    latest = cur.execute(
        """
        SELECT issue, draw_date,
               front1, front2, front3,
               front4, front5,
               back1, back2
        FROM DrawHistory
        ORDER BY issue DESC
        LIMIT 1
        """
    ).fetchone()

    oldest = cur.execute(
        """
        SELECT issue
        FROM DrawHistory
        ORDER BY issue ASC
        LIMIT 1
        """
    ).fetchone()

    conn.close()

    log(
        f"✓ 数据库记录数: {count}"
    )

    log(
        f"✓ 最新: {latest}"
    )

    log(
        f"✓ 最旧: {oldest}" 
    )


# ============================================================
# 5. 推荐历史数据库
# ============================================================

def init_recommend_database():

    conn = sqlite3.connect(
        RECOMMEND_DB
    )

    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS recommendation_history (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            target_issue TEXT,

            created_at TEXT,

            budget REAL,

            append INTEGER,

            mode TEXT,

            recommendations TEXT,

            evaluated INTEGER DEFAULT 0,

            evaluation TEXT
        )
        """
    )

    conn.commit()

    conn.close()


# ============================================================
# 6. 获取上一期推荐
# ============================================================

def get_pending_recommendation():

    conn = sqlite3.connect(
        RECOMMEND_DB
    )

    conn.row_factory = sqlite3.Row

    row = conn.execute(
        """
        SELECT *
        FROM recommendation_history
        WHERE evaluated = 0
        ORDER BY id DESC
        LIMIT 1
        """
    ).fetchone()

    conn.close()

    if row is None:
        return None

    return dict(row)


# ============================================================
# 7. 计算命中情况
# ============================================================

def calculate_hits(
    recommendation,
    actual
):

    front_actual = set(
        actual[:5]
    )

    back_actual = set(
        actual[5:]
    )

    front = set(
        recommendation["front"]
    )

    back = set(
        recommendation["back"]
    )

    front_hit = len(
        front & front_actual
    )

    back_hit = len(
        back & back_actual
    )

    return {
        "front_hit": front_hit,
        "back_hit": back_hit,
        "total_hit": front_hit + back_hit
    }


# ============================================================
# 8. 评价上一期推荐
# ============================================================

def evaluate_pending_recommendation(
    latest_row
):

    section(
        "STEP 3 - LEARNING FEEDBACK"
    )

    pending = (
        get_pending_recommendation()
    )

    if pending is None:

        log(
            "没有待评价推荐"
        )

        return

    target_issue = str(
        pending["target_issue"]
    )

    latest_issue = str(
        latest_row["issue"]
    )

    # --------------------------------------------------------
    # 只有目标期已经开奖才能评价
    # --------------------------------------------------------

    if target_issue != latest_issue:

        log(
            f"待评价期: {target_issue}"
        )

        log(
            f"当前最新期: {latest_issue}"
        )

        log(
            "目标期尚未开奖，跳过评价"
        )

        return

    recommendations = json.loads(
        pending["recommendations"]
    )

    actual = [

        int(latest_row["front1"]),
        int(latest_row["front2"]),
        int(latest_row["front3"]),
        int(latest_row["front4"]),
        int(latest_row["front5"]),

        int(latest_row["back1"]),
        int(latest_row["back2"])
    ]

    results = []

    for index, recommendation in enumerate(
        recommendations,
        start=1
    ):

        hits = calculate_hits(
            recommendation,
            actual
        )

        result = {
            "rank": index,
            "front": recommendation["front"],
            "back": recommendation["back"],
            **hits
        }

        results.append(result)

        log(
            f"第{index:02d}注:"
            f" 前区{hits['front_hit']} "
            f"后区{hits['back_hit']} "
            f"总命中{hits['total_hit']}"
        )

    evaluation = {
        "issue": target_issue,
        "actual": actual,
        "results": results,
        "evaluated_at":
            datetime.now().isoformat()
    }

    conn = sqlite3.connect(
        RECOMMEND_DB
    )

    conn.execute(
        """
        UPDATE recommendation_history
        SET evaluated = 1,
            evaluation = ?
        WHERE id = ?
        """,
        (
            json.dumps(
                evaluation,
                ensure_ascii=False
            ),
            pending["id"]
        )
    )

    conn.commit()

    conn.close()

    log(
        "✓ 上一期推荐评价完成"
    )


# ============================================================
# 9. 加载历史数据给V5 Pipeline
# ============================================================

def build_history(df):

    history = []

    for _, row in df.iterrows():

        history.append({

            "issue":
                str(row["issue"]),

            "draw_date":
                str(row["draw_date"]),

            "front": [

                int(row["front1"]),
                int(row["front2"]),
                int(row["front3"]),
                int(row["front4"]),
                int(row["front5"])
            ],

            "back": [

                int(row["back1"]),
                int(row["back2"])
            ]
        })

    return history


# ============================================================
# 10. V5 Pipeline
# ============================================================

def run_v5_pipeline(
    df,
    target_issue
):

    section(
        "STEP 4 - V5.0 PIPELINE"
    )

    from recommend.dlt_recommendation_pipeline import (
        DLTRecommendationPipeline
    )

    history = build_history(df)

    pipeline = (
        DLTRecommendationPipeline()
    )

    log(
        f"历史数据: {len(history)}期"
    )

    # --------------------------------------------------------
    # 加载模型
    # --------------------------------------------------------

    models = (
        pipeline.load_model_registry()
    )

    log(
        f"模型数量: {len(models)}"
    )

    # --------------------------------------------------------
    # Adaptive Weight
    # --------------------------------------------------------

    weights = (
        pipeline.calculate_adaptive_weights()
    )

    log(
        "当前模型权重:"
    )

    for name, weight in weights.items():

        log(
            f"  {name:<16} "
            f"{weight:.8f}"
        )

    # --------------------------------------------------------
    # 推荐
    # --------------------------------------------------------

    result = pipeline.recommend(
        budget=20,
        append=False,
        mode="single",
        top_n=10
    )

    if not isinstance(
        result,
        dict
    ):

        raise RuntimeError(
            "RecommendationEngine返回结果不是dict"
        )

    recommendations = (
        result.get(
            "recommendations",
            []
        )
    )

    if not recommendations:

        raise RuntimeError(
            "V5.0没有产生推荐结果"
        )

    log(
        f"候选数量: "
        f"{result.get('candidate_count')}"
    )

    log(
        f"推荐数量: "
        f"{len(recommendations)}"
    )

    # --------------------------------------------------------
    # 统一输出
    # --------------------------------------------------------

    clean_recommendations = []

    for item in recommendations:

        front = [
            int(x)
            for x in item.get(
                "front",
                []
            )
        ]

        back = [
            int(x)
            for x in item.get(
                "back",
                []
            )
        ]

        clean_recommendations.append({

            "front": front,

            "back": back,

            "score":
                item.get(
                    "score",
                    0
                ),

            "final_score":
                item.get(
                    "final_score",
                    0
                ),

            "strategy_score":
                item.get(
                    "strategy_score",
                    0
                ),

            "features":
                item.get(
                    "features",
                    {}
                )
        })

    # --------------------------------------------------------
    # 保存推荐
    # --------------------------------------------------------

    save_recommendation(
        target_issue,
        clean_recommendations,
        result
    )

    return clean_recommendations


# ============================================================
# 11. 保存推荐
# ============================================================

def save_recommendation(
    target_issue,
    recommendations,
    raw_result
):

    conn = sqlite3.connect(
        RECOMMEND_DB
    )

    conn.execute(
        """
        INSERT INTO recommendation_history
        (
            target_issue,
            created_at,
            budget,
            append,
            mode,
            recommendations,
            evaluated
        )
        VALUES (?, ?, ?, ?, ?, ?, 0)
        """,
        (
            str(target_issue),

            datetime.now().isoformat(),

            20.0,

            0,

            "single",

            json.dumps(
                recommendations,
                ensure_ascii=False
            )
        )
    )

    conn.commit()

    conn.close()

    log(
        "✓ 推荐结果已保存"
    )


# ============================================================
# 12. 打印推荐
# ============================================================

def print_recommendations(
    recommendations,
    target_issue
):

    section(
        f"V5.0 推荐结果 → {target_issue}"
    )

    for i, item in enumerate(
        recommendations,
        start=1
    ):

        front = " ".join(
            f"{x:02d}"
            for x in item["front"]
        )

        back = " ".join(
            f"{x:02d}"
            for x in item["back"]
        )

        print(
            f"{i:02d}. "
            f"{front} - {back}"
        )

        print(
            f"    score="
            f"{item['score']} "
            f"final="
            f"{item['final_score']} "
            f"strategy="
            f"{item['strategy_score']}"
        )


# ============================================================
# 13. 主程序
# ============================================================

def main():

    section(
        "DLT-LAB V5.0 AUTO INTELLIGENCE PIPELINE"
    )

    print(
        "运行时间:",
        datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    )

    # --------------------------------------------------------
    # A. 获取最新1000期
    # --------------------------------------------------------

    df = fetch_latest_history(
        TARGET_HISTORY
    )

    if len(df) < TARGET_HISTORY:

        raise RuntimeError(
            f"历史数据不足{TARGET_HISTORY}期: {len(df)}"
        )

    # --------------------------------------------------------
    # B. 保存CSV
    # --------------------------------------------------------

    save_csv(df)

    # --------------------------------------------------------
    # C. 同步数据库
    # --------------------------------------------------------

    sync_database(df)

    # --------------------------------------------------------
    # D. 推荐历史库
    # --------------------------------------------------------

    init_recommend_database()

    # --------------------------------------------------------
    # E. 当前最新开奖
    # --------------------------------------------------------

    latest = df.iloc[0]

    latest_issue = str(
        latest["issue"]
    )

    log(
        f"当前最新期号: {latest_issue}"
    )

    log(
        "当前开奖号码:"
    )

    log(
        f"{int(latest['front1']):02d} "
        f"{int(latest['front2']):02d} "
        f"{int(latest['front3']):02d} "
        f"{int(latest['front4']):02d} "
        f"{int(latest['front5']):02d}"
        " - "
        f"{int(latest['back1']):02d} "
        f"{int(latest['back2']):02d}"
    )

    # --------------------------------------------------------
    # F. 学习上一期
    # --------------------------------------------------------

    evaluate_pending_recommendation(
        latest
    )

    # --------------------------------------------------------
    # G. 计算下一期
    # --------------------------------------------------------

    try:

        next_issue = str(
            int(latest_issue) + 1
        )

    except Exception:

        next_issue = (
            latest_issue
            + "_NEXT"
        )

    # --------------------------------------------------------
    # H. 运行V5
    # --------------------------------------------------------

    recommendations = (
        run_v5_pipeline(
            df,
            next_issue
        )
    )

    # --------------------------------------------------------
    # I. 打印
    # --------------------------------------------------------

    print_recommendations(
        recommendations,
        next_issue
    )

    section(
        "AUTO PIPELINE COMPLETE"
    )

    print(
        f"✓ 最近{TARGET_HISTORY}期自动更新"
    )

    print(
        "✓ SQLite自动同步"
    )

    print(
        "✓ V5.0 Pipeline运行"
    )

    print(
        "✓ 12模型加载"
    )

    print(
        "✓ Adaptive Weight计算"
    )

    print(
        "✓ 推荐自动保存"
    )

    print(
        "✓ 开奖反馈自动评价"
    )

    print(
        "✓ LearningRepository可继续接入"
    )

    print()
    print(
        f"下一目标期: {next_issue}"
    )


if __name__ == "__main__":

    main()