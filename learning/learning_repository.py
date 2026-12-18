"""
DLT-LAB V5
Learning Repository V1.0

职责
------------------------------------------------------------
1. 持久化 Learning Engine 产生的学习数据
2. 保存每一期的预测/开奖/模型评价结果
3. 支持查询历史学习记录
4. 支持查询单模型表现
5. 支持查询最近N期
6. 支持统计模型表现
7. 为 Adaptive Weight 提供数据接口

设计原则
------------------------------------------------------------
Learning Engine
        ↓
Learning Repository
        ↓
SQLite
        ↓
Performance Analyzer
        ↓
Adaptive Weight

Repository 只负责数据持久化和查询，
不负责模型预测，也不负责修改模型权重。
"""

from __future__ import annotations

from contextlib import contextmanager

import json
import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional


class LearningRepository:
    """
    DLT-LAB 学习数据仓库。

    默认数据库：

        database/learning.db

    也支持通过 db_path 自定义数据库位置。
    """

    VERSION = "1.0.0"

    def __init__(
        self,
        db_path: Optional[str] = None,
    ):
        """
        初始化 Repository。

        参数
        --------------------------------------------------------
        db_path:
            SQLite 数据库路径。

            不传：
                使用项目根目录/database/learning.db
        """

        self.version = self.VERSION

        if db_path is None:

            project_root = os.path.dirname(
                os.path.dirname(
                    os.path.abspath(__file__)
                )
            )

            database_dir = os.path.join(
                project_root,
                "database",
            )

            os.makedirs(
                database_dir,
                exist_ok=True,
            )

            db_path = os.path.join(
                database_dir,
                "learning.db",
            )

        else:

            db_path = os.path.abspath(
                db_path
            )

            database_dir = os.path.dirname(
                db_path
            )

            if database_dir:
                os.makedirs(
                    database_dir,
                    exist_ok=True,
                )

        self.db_path = db_path

        self._initialize_database()

    # ============================================================
    # 数据库连接
    # ============================================================

    def _connect(self) -> sqlite3.Connection:
        """
        创建 SQLite 连接。
        
        注意：
        SQLite 默认可能不启用 FOREIGN KEY,
        因此每一个新连接都必须显式开启。

        这样才能保证：
         learning_records
                ↓
        model_performance
                ↓
        ON DELETE CASCADE

    删除主记录时，对应模型表现记录会自动删除。
    """

        connection = sqlite3.connect(
            self.db_path
        )
    # --------------------------------------------------------
    # 启用 SQLite 外键约束
    # --------------------------------------------------------

        connection.execute(
        "PRAGMA foreign_keys = ON"
    )
    
        connection.row_factory = (
            sqlite3.Row
        )

        return connection

    # ============================================================
    # 初始化数据库
    # ============================================================

    @contextmanager
    def _connection(self):
        """结束事务后关闭 SQLite 连接。"""
        conn = self._connect()
        try:
            with conn:
                yield conn
        finally:
            conn.close()
    def _initialize_database(self):
        """
        创建数据表和索引。
        """

        with self._connection() as conn:

            cursor = conn.cursor()

            # ----------------------------------------------------
            # 学习记录主表
            # ----------------------------------------------------

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS learning_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    issue TEXT,
                    draw_date TEXT,

                    actual_numbers TEXT NOT NULL,

                    model_count INTEGER DEFAULT 0,

                    created_at TEXT NOT NULL,

                    version TEXT NOT NULL
                )
                """
            )

            # ----------------------------------------------------
            # 模型表现表
            # ----------------------------------------------------

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS model_performance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    record_id INTEGER NOT NULL,

                    issue TEXT,

                    model_name TEXT NOT NULL,

                    predicted_numbers TEXT,

                    top_predictions TEXT,

                    actual_numbers TEXT,

                    hit_numbers TEXT,

                    top_n_hit_numbers TEXT,

                    hit_count INTEGER DEFAULT 0,

                    prediction_count INTEGER DEFAULT 0,

                    actual_count INTEGER DEFAULT 0,

                    precision REAL DEFAULT 0,

                    recall REAL DEFAULT 0,

                    f1 REAL DEFAULT 0,

                    top_n INTEGER DEFAULT 10,

                    top_n_hit_count INTEGER DEFAULT 0,

                    top_n_hit_rate REAL DEFAULT 0,

                    evaluated_at TEXT,

                    created_at TEXT NOT NULL,

                    version TEXT NOT NULL,

                    FOREIGN KEY (
                        record_id
                    )
                    REFERENCES learning_records(id)
                    ON DELETE CASCADE
                )
                """
            )

            # ----------------------------------------------------
            # 索引
            # ----------------------------------------------------

            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_learning_issue
                ON learning_records(issue)
                """
            )

            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_learning_draw_date
                ON learning_records(draw_date)
                """
            )

            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_model_performance_model
                ON model_performance(model_name)
                """
            )

            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_model_performance_issue
                ON model_performance(issue)
                """
            )

            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_model_performance_record
                ON model_performance(record_id)
                """
            )

            conn.commit()

    # ============================================================
    # JSON 工具
    # ============================================================

    @staticmethod
    def _serialize(
        value: Any,
    ) -> str:
        """
        Python 数据转换 JSON。
        """

        try:

            return json.dumps(
                value,
                ensure_ascii=False,
            )

        except (
            TypeError,
            ValueError,
        ):

            return json.dumps(
                str(value),
                ensure_ascii=False,
            )

    # ============================================================

    @staticmethod
    def _deserialize(
        value: Any,
        default: Any = None,
    ) -> Any:
        """
        JSON 转 Python。
        """

        if value is None:
            return default

        if not isinstance(
            value,
            str,
        ):
            return value

        try:

            return json.loads(
                value
            )

        except (
            json.JSONDecodeError,
            TypeError,
            ValueError,
        ):

            return default

    # ============================================================
    # 保存完整学习记录
    # ============================================================

    def save_record(
        self,
        record: Dict[str, Any],
    ) -> int:
        """
        保存 LearningEngine.evaluate()
        返回的完整记录。

        返回：
            record_id
        """

        if not isinstance(
            record,
            dict,
        ):
            raise TypeError(
                "record 必须是 dict"
            )

        actual_numbers = record.get(
            "actual_numbers",
            [],
        )

        model_results = record.get(
            "model_results"
        )
        if model_results is None:
            model_results = record.get(
                "models",
                {}
        )

        created_at = record.get(
            "created_at"
        )

        if not created_at:

            created_at = (
                datetime.now().isoformat(
                    timespec="seconds"
                )
            )

        version = record.get(
            "version",
            self.version,
        )

        with self._connection() as conn:

            cursor = conn.cursor()

            # ----------------------------------------------------
            # 主记录
            # ----------------------------------------------------

            cursor.execute(
                """
                INSERT INTO learning_records (
                    issue,
                    draw_date,
                    actual_numbers,
                    model_count,
                    created_at,
                    version
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    record.get("issue"),
                    record.get("draw_date"),
                    self._serialize(
                        actual_numbers
                    ),
                    len(model_results),
                    created_at,
                    version,
                ),
            )

            record_id = (
                cursor.lastrowid
            )

            # ----------------------------------------------------
            # 模型结果
            # ----------------------------------------------------

            for model_name, result in (
                model_results.items()
            ):

                if not isinstance(
                    result,
                    dict,
                ):
                    result = {}

                cursor.execute(
                    """
                    INSERT INTO model_performance (
                        record_id,
                        issue,
                        model_name,
                        predicted_numbers,
                        top_predictions,
                        actual_numbers,
                        hit_numbers,
                        top_n_hit_numbers,
                        hit_count,
                        prediction_count,
                        actual_count,
                        precision,
                        recall,
                        f1,
                        top_n,
                        top_n_hit_count,
                        top_n_hit_rate,
                        evaluated_at,
                        created_at,
                        version
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    (
                        record_id,

                        record.get(
                            "issue"
                        ),

                        str(
                            model_name
                        ).strip().lower(),

                        self._serialize(
                            result.get(
                                "predicted_numbers",
                                [],
                            )
                        ),

                        self._serialize(
                            result.get(
                                "top_predictions",
                                [],
                            )
                        ),

                        self._serialize(
                            result.get(
                                "actual_numbers",
                                actual_numbers,
                            )
                        ),

                        self._serialize(
                            result.get(
                                "hit_numbers",
                                [],
                            )
                        ),

                        self._serialize(
                            result.get(
                                "top_n_hit_numbers",
                                [],
                            )
                        ),

                        self._safe_int(
                            result.get(
                                "hit_count",
                                0,
                            )
                        ),

                        self._safe_int(
                            result.get(
                                "prediction_count",
                                0,
                            )
                        ),

                        self._safe_int(
                            result.get(
                                "actual_count",
                                0,
                            )
                        ),

                        self._safe_float(
                            result.get(
                                "precision",
                                0.0,
                            )
                        ),

                        self._safe_float(
                            result.get(
                                "recall",
                                0.0,
                            )
                        ),

                        self._safe_float(
                            result.get(
                                "f1",
                                0.0,
                            )
                        ),

                        self._safe_int(
                            result.get(
                                "top_n",
                                10,
                            )
                        ),

                        self._safe_int(
                            result.get(
                                "top_n_hit_count",
                                0,
                            )
                        ),

                        self._safe_float(
                            result.get(
                                "top_n_hit_rate",
                                0.0,
                            )
                        ),

                        result.get(
                            "evaluated_at"
                        ),

                        created_at,

                        version,
                    ),
                )

            conn.commit()

        return int(
            record_id
        )

    # ============================================================
    # 保存多条记录
    # ============================================================

    def save_records(
        self,
        records: List[
            Dict[str, Any]
        ],
    ) -> List[int]:
        """
        批量保存学习记录。
        """

        if not isinstance(
            records,
            list,
        ):
            raise TypeError(
                "records 必须是 list"
            )

        ids = []

        for record in records:

            record_id = self.save_record(
                record
            )

            ids.append(
                record_id
            )

        return ids

    # ============================================================
    # 查询完整记录
    # ============================================================

    def get_record(
        self,
        record_id: int,
    ) -> Optional[
        Dict[str, Any]
    ]:
        """
        根据 record_id 查询完整记录。
        """

        with self._connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT *
                FROM learning_records
                WHERE id = ?
                """,
                (
                    record_id,
                ),
            )

            row = cursor.fetchone()

            if row is None:
                return None

            record = {
                "id": row["id"],
                "issue": row["issue"],
                "draw_date": row["draw_date"],
                "actual_numbers": (
                    self._deserialize(
                        row[
                            "actual_numbers"
                        ],
                        [],
                    )
                ),
                "model_count": row[
                    "model_count"
                ],
                "created_at": row[
                    "created_at"
                ],
                "version": row[
                    "version"
                ],
                "model_results": {},
            }

            cursor.execute(
                """
                SELECT *
                FROM model_performance
                WHERE record_id = ?
                ORDER BY id ASC
                """,
                (
                    record_id,
                ),
            )

            rows = cursor.fetchall()

            for model_row in rows:

                result = (
                    self._row_to_model_result(
                        model_row
                    )
                )

                record[
                    "model_results"
                ][
                    result["model"]
                ] = result

            return record

    # ============================================================
    # 根据期号查询
    # ============================================================

    def get_record_by_issue(
        self,
        issue: str,
    ) -> Optional[
        Dict[str, Any]
    ]:
        """
        根据期号查询记录。
        """

        with self._connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT id
                FROM learning_records
                WHERE issue = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (
                    str(issue),
                ),
            )

            row = cursor.fetchone()

            if row is None:
                return None

            record_id = row[
                "id"
            ]

        return self.get_record(
            record_id
        )

    # ============================================================
    # 查询最近记录
    # ============================================================

    def get_recent_records(
        self,
        limit: int = 10,
    ) -> List[
        Dict[str, Any]
    ]:
        """
        查询最近N期。
        """

        limit = self._safe_int(
            limit,
            10,
        )

        limit = max(
            limit,
            1,
        )

        with self._connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT id
                FROM learning_records
                ORDER BY id DESC
                LIMIT ?
                """,
                (
                    limit,
                ),
            )

            rows = cursor.fetchall()

        records = []

        for row in rows:

            record = self.get_record(
                row["id"]
            )

            if record is not None:
                records.append(
                    record
                )

        # 返回时间顺序
        records.reverse()

        return records

    # ============================================================
    # 查询模型历史
    # ============================================================

    def get_model_history(
        self,
        model_name: str,
        limit: Optional[int] = None,
    ) -> List[
        Dict[str, Any]
    ]:
        """
        查询指定模型历史表现。
        """

        model_name = str(
            model_name
        ).strip().lower()

        sql = """
            SELECT *
            FROM model_performance
            WHERE model_name = ?
            ORDER BY id ASC
        """

        params = [
            model_name
        ]

        if limit is not None:

            limit = max(
                self._safe_int(
                    limit,
                    10,
                ),
                1,
            )

            sql += """
                LIMIT ?
            """

            params.append(
                limit
            )

        with self._connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                sql,
                tuple(params),
            )

            rows = cursor.fetchall()

        return [
            self._row_to_model_result(
                row
            )
            for row in rows
        ]

    # ============================================================
    # 查询全部模型
    # ============================================================

    def get_model_names(
        self,
    ) -> List[str]:
        """
        获取数据库中全部模型名称。
        """

        with self._connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT DISTINCT model_name
                FROM model_performance
                ORDER BY model_name
                """
            )

            rows = cursor.fetchall()

        return [
            row["model_name"]
            for row in rows
        ]

    # ============================================================
    # 统计模型表现
    # ============================================================

    def summarize_model(
        self,
        model_name: str,
    ) -> Dict[str, Any]:
        """
        从数据库直接统计模型表现。
        """

        history = (
            self.get_model_history(
                model_name
            )
        )

        model_name = str(
            model_name
        ).strip().lower()

        if not history:

            return {
                "model": model_name,
                "periods": 0,
                "total_hits": 0,
                "average_hits": 0.0,
                "max_hits": 0,
                "min_hits": 0,
                "average_precision": 0.0,
                "average_recall": 0.0,
                "average_f1": 0.0,
                "average_top_n_hit_rate": 0.0,
                "hit_periods": 0,
                "hit_period_rate": 0.0,
            }

        hit_counts = [
            self._safe_int(
                item.get(
                    "hit_count",
                    0,
                )
            )
            for item in history
        ]

        precisions = [
            self._safe_float(
                item.get(
                    "precision",
                    0.0,
                )
            )
            for item in history
        ]

        recalls = [
            self._safe_float(
                item.get(
                    "recall",
                    0.0,
                )
            )
            for item in history
        ]

        f1_scores = [
            self._safe_float(
                item.get(
                    "f1",
                    0.0,
                )
            )
            for item in history
        ]

        top_n_rates = [
            self._safe_float(
                item.get(
                    "top_n_hit_rate",
                    0.0,
                )
            )
            for item in history
        ]

        periods = len(
            history
        )

        hit_periods = sum(
            1
            for value in hit_counts
            if value > 0
        )

        return {
            "model": model_name,

            "periods": periods,

            "total_hits": sum(
                hit_counts
            ),

            "average_hits": round(
                sum(hit_counts)
                / periods,
                6,
            ),

            "max_hits": max(
                hit_counts
            ),

            "min_hits": min(
                hit_counts
            ),

            "average_precision": round(
                sum(precisions)
                / periods,
                6,
            ),

            "average_recall": round(
                sum(recalls)
                / periods,
                6,
            ),

            "average_f1": round(
                sum(f1_scores)
                / periods,
                6,
            ),

            "average_top_n_hit_rate": (
                round(
                    sum(top_n_rates)
                    / periods,
                    6,
                )
            ),

            "hit_periods": (
                hit_periods
            ),

            "hit_period_rate": round(
                hit_periods
                / periods,
                6,
            ),
        }

    # ============================================================
    # 全部模型统计
    # ============================================================

    def summarize_all_models(
        self,
    ) -> Dict[
        str,
        Dict[str, Any]
    ]:
        """
        统计全部模型。
        """

        result = {}

        for model_name in (
            self.get_model_names()
        ):

            result[model_name] = (
                self.summarize_model(
                    model_name
                )
            )

        return result

    # ============================================================
    # 模型排名
    # ============================================================

    def rank_models(
        self,
        metric: str = "average_f1",
    ) -> List[
        Dict[str, Any]
    ]:
        """
        按指标进行模型排名。
        """

        summaries = (
            self.summarize_all_models()
        )

        ranking = list(
            summaries.values()
        )

        ranking.sort(
            key=lambda item: self._safe_float(
                item.get(
                    metric,
                    0.0,
                )
            ),
            reverse=True,
        )

        for index, item in enumerate(
            ranking,
            start=1,
        ):

            item["rank"] = index

        return ranking

    # ============================================================
    # 数据库统计
    # ============================================================

    def count_records(
        self,
    ) -> int:
        """
        学习期数。
        """

        with self._connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT COUNT(*) AS count
                FROM learning_records
                """
            )

            row = cursor.fetchone()

        return int(
            row["count"]
        )

    # ============================================================

    def count_model_records(
        self,
        model_name: Optional[str] = None,
    ) -> int:
        """
        模型评价记录数量。
        """

        with self._connection() as conn:

            cursor = conn.cursor()

            if model_name is None:

                cursor.execute(
                    """
                    SELECT COUNT(*) AS count
                    FROM model_performance
                    """
                )

                row = cursor.fetchone()

            else:

                cursor.execute(
                    """
                    SELECT COUNT(*) AS count
                    FROM model_performance
                    WHERE model_name = ?
                    """,
                    (
                        str(
                            model_name
                        ).strip().lower(),
                    ),
                )

                row = cursor.fetchone()

        return int(
            row["count"]
        )

    # ============================================================
    # 删除
    # ============================================================

    def delete_record(
        self,
        record_id: int,
    ) -> bool:
        """
        删除一条学习记录。

        模型表现记录通过 FOREIGN KEY CASCADE 删除。
        """

        with self._connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                DELETE FROM learning_records
                WHERE id = ?
                """,
                (
                    record_id,
                ),
            )

            deleted = (
                cursor.rowcount > 0
            )

            conn.commit()

        return deleted

    # ============================================================
    # 清空数据库
    # ============================================================

    def clear(
        self,
    ):
        """
        清空全部学习数据。
        """

        with self._connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                DELETE FROM model_performance
                """
            )

            cursor.execute(
                """
                DELETE FROM learning_records
                """
            )

            conn.commit()

    # ============================================================
    # 数据库信息
    # ============================================================

    def status(
        self,
    ) -> Dict[str, Any]:
        """
        返回 Repository 状态。
        """

        return {
            "version": self.version,
            "db_path": self.db_path,
            "record_count": (
                self.count_records()
            ),
            "model_record_count": (
                self.count_model_records()
            ),
            "models": (
                self.get_model_names()
            ),
        }

    # ============================================================
    # 内部转换
    # ============================================================

    def _row_to_model_result(
        self,
        row: sqlite3.Row,
    ) -> Dict[str, Any]:
        """
        SQLite Row →
        标准模型表现 dict。
        """

        return {
            "id": row["id"],

            "record_id": row[
                "record_id"
            ],

            "issue": row["issue"],

            "model": row[
                "model_name"
            ],

            "predicted_numbers": (
                self._deserialize(
                    row[
                        "predicted_numbers"
                    ],
                    [],
                )
            ),

            "top_predictions": (
                self._deserialize(
                    row[
                        "top_predictions"
                    ],
                    [],
                )
            ),

            "actual_numbers": (
                self._deserialize(
                    row[
                        "actual_numbers"
                    ],
                    [],
                )
            ),

            "hit_numbers": (
                self._deserialize(
                    row[
                        "hit_numbers"
                    ],
                    [],
                )
            ),

            "top_n_hit_numbers": (
                self._deserialize(
                    row[
                        "top_n_hit_numbers"
                    ],
                    [],
                )
            ),

            "hit_count": row[
                "hit_count"
            ],

            "prediction_count": row[
                "prediction_count"
            ],

            "actual_count": row[
                "actual_count"
            ],

            "precision": row[
                "precision"
            ],

            "recall": row[
                "recall"
            ],

            "f1": row[
                "f1"
            ],

            "top_n": row[
                "top_n"
            ],

            "top_n_hit_count": row[
                "top_n_hit_count"
            ],

            "top_n_hit_rate": row[
                "top_n_hit_rate"
            ],

            "evaluated_at": row[
                "evaluated_at"
            ],

            "created_at": row[
                "created_at"
            ],

            "version": row[
                "version"
            ],
        }

    # ============================================================
    # 安全转换
    # ============================================================

    @staticmethod
    def _safe_int(
        value: Any,
        default: int = 0,
    ) -> int:

        try:

            return int(value)

        except (
            TypeError,
            ValueError,
        ):

            return default

    # ============================================================

    @staticmethod
    def _safe_float(
        value: Any,
        default: float = 0.0,
    ) -> float:

        try:

            return float(value)

        except (
            TypeError,
            ValueError,
        ):

            return default