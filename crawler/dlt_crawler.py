"""
DLT-LAB V5.0
大乐透历史数据自动更新器

功能：
1. 从体彩历史开奖接口获取大乐透数据
2. 自动获取最新开奖数据
3. 与本地历史数据合并
4. 自动去重
5. 自动校验期号和号码
6. 自动按照期号排序
7. 日常更新默认保留最近 DEFAULT_HISTORY_COUNT 期
8. 同步 CSV
9. 同步 SQLite database/dlt_lab.db
10. 更新失败时保护原始数据
11. 支持手动指定保留期数
"""

from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import requests


# ============================================================
# 项目路径
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data"
DATABASE_DIR = ROOT / "database"

SAVE_PATH = DATA_DIR / "dlt_history.csv"

DB_PATH = DATABASE_DIR / "dlt_lab.db"

# 默认只保留最近 DEFAULT_HISTORY_COUNT 期
DEFAULT_HISTORY_COUNT = 1000


# ============================================================
# API
# ============================================================

URL = (
    "https://webapi.sporttery.cn/"
    "gateway/lottery/getHistoryPageListV1.qry"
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
        "text/javascript, */*; q=0.01",

}


# ============================================================
# 数据字段
# ============================================================

COLUMNS = [
    "issue",
    "draw_date",
    "front1",
    "front2",
    "front3",
    "front4",
    "front5",
    "back1",
    "back2",
]


# ============================================================
# 大乐透号码范围
# ============================================================

FRONT_MIN = 1
FRONT_MAX = 35

BACK_MIN = 1
BACK_MAX = 12

FRONT_COUNT = 5
BACK_COUNT = 2


# ============================================================
# 请求配置
# ============================================================

PAGE_SIZE = 50

REQUEST_TIMEOUT = 15

MAX_RETRY = 3

REQUEST_INTERVAL = 1.5


# ============================================================
# 创建目录
# ============================================================

def ensure_directories() -> None:

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    DATABASE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )


# ============================================================
# 创建 HTTP Session
# ============================================================

def create_session() -> requests.Session:

    session = requests.Session()

    session.headers.update(
        HEADERS
    )

    return session


# ============================================================
# 获取单页
# ============================================================

def get_page(
    session: requests.Session,
    page_no: int,
    page_size: int = PAGE_SIZE,
) -> List[Dict[str, Any]]:

    params = {

        "gameNo": "85",

        "provinceId": "0",

        "pageSize": str(
            page_size
        ),

        "isVerify": "1",

        "pageNo": str(
            page_no
        ),

    }

    for attempt in range(
        1,
        MAX_RETRY + 1
    ):

        try:

            response = session.get(
                URL,
                params=params,
                timeout=REQUEST_TIMEOUT
            )

            if response.status_code != 200:

                print(
                    f"第 {page_no} 页请求失败 "
                    f"HTTP={response.status_code} "
                    f"(第 {attempt}/{MAX_RETRY} 次)"
                )

                if attempt < MAX_RETRY:

                    time.sleep(2)

                continue

            data = response.json()

            if not isinstance(
                data,
                dict
            ):

                print(
                    f"第 {page_no} 页返回格式错误"
                )

                continue

            value = data.get(
                "value"
            )

            if not isinstance(
                value,
                dict
            ):

                print(
                    f"第 {page_no} 页缺少 value"
                )

                continue

            rows = value.get(
                "list",
                []
            )

            if not isinstance(
                rows,
                list
            ):

                print(
                    f"第 {page_no} 页 list 格式错误"
                )

                continue

            return rows

        except requests.RequestException as exc:

            print(
                f"第 {page_no} 页网络错误: "
                f"{exc}"
            )

        except ValueError as exc:

            print(
                f"第 {page_no} 页 JSON解析失败: "
                f"{exc}"
            )

        except Exception as exc:

            print(
                f"第 {page_no} 页未知错误: "
                f"{type(exc).__name__}: {exc}"
            )

        if attempt < MAX_RETRY:

            time.sleep(2)

    return []


# ============================================================
# API记录转换
# ============================================================

def parse_api_item(
    item: Dict[str, Any]
) -> Optional[Dict[str, Any]]:

    try:

        issue = str(
            item.get(
                "lotteryDrawNum",
                ""
            )
        ).strip()

        draw_date = str(
            item.get(
                "lotteryDrawTime",
                ""
            )
        ).strip()

        result = str(
            item.get(
                "lotteryDrawResult",
                ""
            )
        ).strip()

        if not issue:
            return None

        if not result:
            return None

        nums = result.split()

        if len(nums) != 7:

            print(
                f"⚠️ 期号 {issue} "
                f"号码数量异常: {nums}"
            )

            return None

        nums = [
            int(x)
            for x in nums
        ]

        front = nums[:5]

        back = nums[5:]

        # ----------------------------------------------------
        # 前区
        # ----------------------------------------------------

        if len(front) != FRONT_COUNT:

            return None

        if len(set(front)) != FRONT_COUNT:

            print(
                f"⚠️ 期号 {issue} "
                f"前区存在重复号码: {front}"
            )

            return None

        if not all(
            FRONT_MIN <= x <= FRONT_MAX
            for x in front
        ):

            print(
                f"⚠️ 期号 {issue} "
                f"前区号码越界: {front}"
            )

            return None

        # ----------------------------------------------------
        # 后区
        # ----------------------------------------------------

        if len(back) != BACK_COUNT:

            return None

        if len(set(back)) != BACK_COUNT:

            print(
                f"⚠️ 期号 {issue} "
                f"后区存在重复号码: {back}"
            )

            return None

        if not all(
            BACK_MIN <= x <= BACK_MAX
            for x in back
        ):

            print(
                f"⚠️ 期号 {issue} "
                f"后区号码越界: {back}"
            )

            return None

        # ----------------------------------------------------
        # 大乐透官方结果通常已经排序
        # 这里再次排序，保证数据库规范
        # ----------------------------------------------------

        front.sort()

        back.sort()

        return {

            "issue": issue,

            "draw_date": draw_date,

            "front1": front[0],
            "front2": front[1],
            "front3": front[2],
            "front4": front[3],
            "front5": front[4],

            "back1": back[0],
            "back2": back[1],

        }

    except Exception as exc:

        print(
            f"⚠️ 解析开奖记录失败: "
            f"{exc}"
        )

        return None


# ============================================================
# 抓取历史数据
# ============================================================

def fetch_history(
    total: int = DEFAULT_HISTORY_COUNT
) -> List[Dict[str, Any]]:

    print()
    print("=" * 72)
    print("开始获取大乐透最新历史数据")
    print("=" * 72)

    session = create_session()

    records: List[
        Dict[str, Any]
    ] = []

    page = 1

    max_pages = (
        total + PAGE_SIZE - 1
    ) // PAGE_SIZE

    while len(records) < total:

        if page > max_pages:

            break

        print(
            f"正在获取第 "
            f"{page}/{max_pages} 页..."
        )

        rows = get_page(
            session=session,
            page_no=page,
            page_size=PAGE_SIZE
        )

        if not rows:

            print(
                f"第 {page} 页没有返回数据"
            )

            break

        for item in rows:

            record = parse_api_item(
                item
            )

            if record is not None:

                records.append(
                    record
                )

            if len(records) >= total:

                break

        print(
            f"当前有效记录: "
            f"{len(records)}"
        )

        page += 1

        if len(records) < total:

            time.sleep(
                REQUEST_INTERVAL
            )

    # --------------------------------------------------------
    # 去重
    # --------------------------------------------------------

    unique = {}

    for record in records:

        unique[
            record["issue"]
        ] = record

    records = list(
        unique.values()
    )

    # --------------------------------------------------------
    # 排序：新 → 旧
    # --------------------------------------------------------

    records.sort(
        key=lambda x: int(
            x["issue"]
        ),
        reverse=True
    )

    records = records[
        :total
    ]

    print()
    print(
        f"✓ API有效记录: "
        f"{len(records)}"
    )

    if records:

        print(
            f"最新期号: "
            f"{records[0]['issue']}"
        )

        print(
            f"最旧期号: "
            f"{records[-1]['issue']}"
        )

    return records


# ============================================================
# 读取本地 CSV
# ============================================================

def load_local_csv() -> pd.DataFrame:

    if not SAVE_PATH.exists():

        return pd.DataFrame(
            columns=COLUMNS
        )

    try:

        df = pd.read_csv(
            SAVE_PATH,
            dtype={
                "issue": str
            }
        )

        for column in COLUMNS:

            if column not in df.columns:

                raise ValueError(
                    f"本地CSV缺少字段: {column}"
                )

        return df[
            COLUMNS
        ].copy()

    except Exception as exc:

        print(
            f"⚠️ 本地CSV读取失败: {exc}"
        )

        return pd.DataFrame(
            columns=COLUMNS
        )


# ============================================================
# 合并历史数据
# ============================================================

def merge_history(
    new_records: List[Dict[str, Any]],
    keep_count: int = DEFAULT_HISTORY_COUNT,
) -> pd.DataFrame:

    local_df = load_local_csv()

    new_df = pd.DataFrame(
        new_records,
        columns=COLUMNS
    )

    print()
    print(
        f"本地原有数据: "
        f"{len(local_df)} 期"
    )

    print(
        f"API获取数据: "
        f"{len(new_df)} 期"
    )

    # --------------------------------------------------------
    # 合并
    # --------------------------------------------------------

    combined = pd.concat(
        [
            local_df,
            new_df
        ],
        ignore_index=True
    )

    if combined.empty:

        raise RuntimeError(
            "没有任何可用历史数据"
        )

    # --------------------------------------------------------
    # 统一类型
    # --------------------------------------------------------

    combined["issue"] = (
        combined["issue"]
        .astype(str)
        .str.strip()
    )

    # --------------------------------------------------------
    # 删除非法期号
    # --------------------------------------------------------

    combined = combined[
        combined["issue"].str.len() > 0
    ]

    # --------------------------------------------------------
    # 去重
    # --------------------------------------------------------

    combined = combined.drop_duplicates(
        subset=["issue"],
        keep="first"
    )

    # --------------------------------------------------------
    # 转换数字
    # --------------------------------------------------------

    number_columns = [
        "front1",
        "front2",
        "front3",
        "front4",
        "front5",
        "back1",
        "back2",
    ]

    for column in number_columns:

        combined[column] = pd.to_numeric(
            combined[column],
            errors="coerce"
        )

    # --------------------------------------------------------
    # 删除无效数据
    # --------------------------------------------------------

    combined = combined.dropna(
        subset=COLUMNS
    )

    # --------------------------------------------------------
    # 按期号从新到旧
    # --------------------------------------------------------

    combined["_issue_num"] = pd.to_numeric(
        combined["issue"],
        errors="coerce"
    )

    combined = combined.dropna(
        subset=["_issue_num"]
    )

    combined = combined.sort_values(
        "_issue_num",
        ascending=False
    )

    # --------------------------------------------------------
    # 最近 keep_count 期
    # --------------------------------------------------------

    combined = combined.head(
        keep_count
    )

    combined = combined.drop(
        columns=["_issue_num"]
    )

    combined = combined[
        COLUMNS
    ]

    # --------------------------------------------------------
    # 数字类型
    # --------------------------------------------------------

    for column in number_columns:

        combined[column] = (
            combined[column]
            .astype(int)
        )

    return combined.reset_index(
        drop=True
    )


# ============================================================
# 数据完整性检查
# ============================================================

def validate_dataframe(
    df: pd.DataFrame
) -> None:

    print()
    print("=" * 72)
    print("数据完整性检查")
    print("=" * 72)

    if df.empty:

        raise ValueError(
            "历史数据为空"
        )

    if len(df) > DEFAULT_HISTORY_COUNT:

        raise ValueError(
            f"历史数据超过{DEFAULT_HISTORY_COUNT}期"
        )

    # --------------------------------------------------------
    # 字段
    # --------------------------------------------------------

    missing = [
        x
        for x in COLUMNS
        if x not in df.columns
    ]

    if missing:

        raise ValueError(
            f"缺少字段: {missing}"
        )

    # --------------------------------------------------------
    # 期号
    # --------------------------------------------------------

    if df["issue"].duplicated().any():

        raise ValueError(
            "存在重复期号"
        )

    # --------------------------------------------------------
    # 前区
    # --------------------------------------------------------

    front_columns = [
        "front1",
        "front2",
        "front3",
        "front4",
        "front5",
    ]

    for _, row in df.iterrows():

        issue = row["issue"]

        front = [
            int(row[x])
            for x in front_columns
        ]

        back = [
            int(row["back1"]),
            int(row["back2"])
        ]

        if len(
            set(front)
        ) != 5:

            raise ValueError(
                f"{issue} 前区重复: "
                f"{front}"
            )

        if not all(
            1 <= x <= 35
            for x in front
        ):

            raise ValueError(
                f"{issue} 前区越界: "
                f"{front}"
            )

        if len(
            set(back)
        ) != 2:

            raise ValueError(
                f"{issue} 后区重复: "
                f"{back}"
            )

        if not all(
            1 <= x <= 12
            for x in back
        ):

            raise ValueError(
                f"{issue} 后区越界: "
                f"{back}"
            )

    print(
        f"✓ 数据量: {len(df)}"
    )

    print(
        f"✓ 最新期号: {df.iloc[0]['issue']}"
    )

    print(
        f"✓ 最旧期号: {df.iloc[-1]['issue']}"
    )

    print(
        "✓ 期号无重复"
    )

    print(
        "✓ 前区号码合法"
    )

    print(
        "✓ 后区号码合法"
    )


# ============================================================
# 保存 CSV
# ============================================================

def save_csv(
    df: pd.DataFrame
) -> None:

    temp_path = (
        DATA_DIR /
        "dlt_history.tmp.csv"
    )

    # --------------------------------------------------------
    # 先写临时文件
    # --------------------------------------------------------

    df.to_csv(
        temp_path,
        index=False,
        encoding="utf-8-sig"
    )

    # --------------------------------------------------------
    # 成功后替换
    # --------------------------------------------------------

    os.replace(
        temp_path,
        SAVE_PATH
    )

    print(
        f"✓ CSV已更新: "
        f"{SAVE_PATH}"
    )


# ============================================================
# 初始化 SQLite
# ============================================================

def initialize_database(
    connection: sqlite3.Connection
) -> None:

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS DrawHistory (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            issue TEXT NOT NULL UNIQUE,

            draw_date TEXT NOT NULL,

            front1 INTEGER NOT NULL,

            front2 INTEGER NOT NULL,

            front3 INTEGER NOT NULL,

            front4 INTEGER NOT NULL,

            front5 INTEGER NOT NULL,

            back1 INTEGER NOT NULL,

            back2 INTEGER NOT NULL

        )
        """
    )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS
        idx_drawhistory_issue
        ON DrawHistory(issue)
        """
    )

    connection.commit()


# ============================================================
# 同步 SQLite
# ============================================================

def save_database(
    df: pd.DataFrame
) -> None:

    print()
    print("=" * 72)
    print("同步 SQLite 数据库")
    print("=" * 72)

    connection = sqlite3.connect(
        DB_PATH
    )

    try:

        initialize_database(
            connection
        )

        # ----------------------------------------------------
        # 使用事务
        # ----------------------------------------------------

        with connection:

            # ----------------------------------------------
            # 清理旧数据
            # ----------------------------------------------

            connection.execute(
                "DELETE FROM DrawHistory"
            )

            # ----------------------------------------------
            # 插入本次更新的历史记录
            # ----------------------------------------------

            rows = []

            for _, row in df.iterrows():

                rows.append(
                    (
                        str(row["issue"]),
                        str(row["draw_date"]),
                        int(row["front1"]),
                        int(row["front2"]),
                        int(row["front3"]),
                        int(row["front4"]),
                        int(row["front5"]),
                        int(row["back1"]),
                        int(row["back2"]),
                    )
                )

            connection.executemany(
                """
                INSERT INTO DrawHistory (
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
                rows
            )

        count = connection.execute(
            "SELECT COUNT(*) "
            "FROM DrawHistory"
        ).fetchone()[0]

        print(
            f"✓ SQLite更新完成"
        )

        print(
            f"✓ DrawHistory记录数: "
            f"{count}"
        )

    finally:

        connection.close()


# ============================================================
# 数据库检查
# ============================================================

def check_database() -> None:

    connection = sqlite3.connect(
        DB_PATH
    )

    try:

        count = connection.execute(
            "SELECT COUNT(*) "
            "FROM DrawHistory"
        ).fetchone()[0]

        latest = connection.execute(
            """
            SELECT issue
            FROM DrawHistory
            ORDER BY CAST(issue AS INTEGER) DESC
            LIMIT 1
            """
        ).fetchone()

        oldest = connection.execute(
            """
            SELECT issue
            FROM DrawHistory
            ORDER BY CAST(issue AS INTEGER) ASC
            LIMIT 1
            """
        ).fetchone()

        print()
        print(
            "数据库最终状态:"
        )

        print(
            f"  记录数: {count}"
        )

        print(
            f"  最新期号: "
            f"{latest[0] if latest else 'N/A'}"
        )

        print(
            f"  最旧期号: "
            f"{oldest[0] if oldest else 'N/A'}"
        )

    finally:

        connection.close()


# ============================================================
# 主更新函数
# ============================================================

def update_history(
    keep_count: int = DEFAULT_HISTORY_COUNT
) -> pd.DataFrame:

    print()
    print("#" * 72)
    print("DLT-LAB V5.0 自动历史数据更新")
    print("#" * 72)

    print()
    print(
        f"目标: 最近 {keep_count} 期"
    )

    print(
        f"CSV : {SAVE_PATH}"
    )

    print(
        f"DB  : {DB_PATH}"
    )

    # --------------------------------------------------------
    # 目录
    # --------------------------------------------------------

    ensure_directories()

    # --------------------------------------------------------
    # API
    # --------------------------------------------------------

    new_records = fetch_history(
        total=keep_count
    )

    if not new_records:

        raise RuntimeError(
            "API没有获取到有效数据，"
            "为了保护本地数据，本次不会覆盖CSV。"
        )

    # --------------------------------------------------------
    # 合并
    # --------------------------------------------------------

    df = merge_history(
        new_records=new_records,
        keep_count=keep_count
    )

    # --------------------------------------------------------
    # 校验
    # --------------------------------------------------------

    validate_dataframe(
        df
    )

    # --------------------------------------------------------
    # 保存CSV
    # --------------------------------------------------------

    save_csv(
        df
    )

    # --------------------------------------------------------
    # 保存数据库
    # --------------------------------------------------------

    save_database(
        df
    )

    # --------------------------------------------------------
    # 检查数据库
    # --------------------------------------------------------

    check_database()

    # --------------------------------------------------------
    # 完成
    # --------------------------------------------------------

    print()
    print("#" * 72)
    print("✓ DLT-LAB V5.0 历史数据更新完成")
    print("#" * 72)

    print()
    print(
        f"最终数据量: {len(df)}"
    )

    print(
        f"最新期号: {df.iloc[0]['issue']}"
    )

    print(
        f"最旧期号: {df.iloc[-1]['issue']}"
    )

    return df


# ============================================================
# Entry
# ============================================================

if __name__ == "__main__":

    try:

        update_history(
            keep_count=DEFAULT_HISTORY_COUNT
        )

    except KeyboardInterrupt:

        print()
        print(
            "用户取消更新"
        )

    except Exception as exc:

        print()
        print("#" * 72)
        print("❌ 数据更新失败")
        print("#" * 72)

        print(
            f"错误类型: "
            f"{type(exc).__name__}"
        )

        print(
            f"错误信息: "
            f"{exc}"
        )

        raise