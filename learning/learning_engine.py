"""
DLT-LAB V5.2
Learning Engine V1.1

职责
------------------------------------------------------------
1. 接收某一期模型预测结果
2. 接收真实开奖号码
3. 对每一个模型进行独立评价
4. 计算命中数量
5. 记录命中号码
6. 计算命中率
7. 计算 Top-N 表现
8. 保存历史评价记录
9. 提供模型长期表现统计
10. 为 Adaptive Weight 提供标准化数据接口
11. 支持 LearningRepository 持久化

设计原则
------------------------------------------------------------

Learning Engine
      ↓
Prediction
      ↓
Evaluation
      ↓
Learning Record
      ↓
Learning Repository
      ↓
SQLite

V1.1 开始支持：

    LearningEngine()
        ↓
    内存模式

以及：

    LearningEngine(repository)
        ↓
    Repository 持久化模式

兼容旧接口：

    LearningEngine(history=[...])

------------------------------------------------------------
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from statistics import mean, pstdev
from typing import Any, Dict, List, Optional


class LearningEngine:
    """
    DLT-LAB 学习评价引擎。

    支持两种运行模式：

    1. 内存模式

        engine = LearningEngine()

    2. Repository 模式

        engine = LearningEngine(repository)

    也支持：

        engine = LearningEngine(
            repository=repository,
            history=[...],
        )

    Repository 只负责持久化，
    Engine 负责评价和学习记录生成。
    """

    VERSION = "1.0.0"

    # ============================================================
    # 初始化
    # ============================================================

    def __init__(
        self,
        repository: Any = None,
        history: Optional[
            List[Dict[str, Any]]
        ] = None,
        top_n: int = 10,
    ):
        """
        初始化 Learning Engine。

        参数
        --------------------------------------------------------

        repository:
            LearningRepository 实例。

        history:
            可选的内存历史记录。

        top_n:
            默认 Top-N。

        兼容：

            LearningEngine()

            LearningEngine(repository)

            LearningEngine(
                repository=repository
            )

            LearningEngine(
                history=[...]
            )
        """

        self.version = self.VERSION

        # --------------------------------------------------------
        # 兼容旧版：
        #
        # 以前：
        #
        # LearningEngine(history)
        #
        # 如果第一个参数是 list，
        # 自动认为它是 history。
        # --------------------------------------------------------

        if repository is not None:

            if isinstance(
                repository,
                (list, tuple),
            ):

                if history is None:

                    history = list(
                        repository
                    )

                    repository = None

        self.repository = repository

        # --------------------------------------------------------
        # history 必须始终是 List
        # --------------------------------------------------------

        if history is None:

            self.history = []

        elif isinstance(
            history,
            list,
        ):

            self.history = history

        else:

            try:

                self.history = list(
                    history
                )

            except TypeError:

                self.history = []

        # --------------------------------------------------------
        # Top-N
        # --------------------------------------------------------

        try:

            self.top_n = max(
                int(top_n),
                1,
            )

        except (
            TypeError,
            ValueError,
        ):

            self.top_n = 10

    # ============================================================
    # Repository 判断
    # ============================================================

    def _has_repository(
        self,
    ) -> bool:
        """
        判断是否连接 LearningRepository。

        使用鸭子类型，
        避免 LearningEngine 与 Repository
        产生不必要的循环依赖。
        """

        if self.repository is None:
            return False

        return (
            hasattr(
                self.repository,
                "save_record",
            )
            and hasattr(
                self.repository,
                "get_record",
            )
        )

    # ============================================================
    # Repository 历史同步
    # ============================================================

    def _load_repository_history(
        self,
    ) -> List[Dict[str, Any]]:
        """
        从 Repository 读取历史记录。

        如果 Repository 不存在，
        返回当前内存 history。

        如果 Repository 查询失败，
        不影响 Engine 正常运行。
        """

        if not self._has_repository():

            return deepcopy(
                self.history
            )

        try:

            records = (
                self.repository.get_recent_records(
                    limit=1000000
                )
            )

            if isinstance(
                records,
                list,
            ):

                return deepcopy(
                    records
                )

        except Exception:
            # Repository 读取失败时，
            # 保持 Engine 可用。
            pass

        return deepcopy(
            self.history
        )

    # ============================================================
    # 基础工具
    # ============================================================

    @staticmethod
    def _normalize_number(
        number: Any,
    ) -> Optional[int]:
        """
        标准化号码。

        例如：

            "08" -> 8
            8    -> 8
            8.0  -> 8

        非法数据返回 None。
        """

        try:

            value = float(
                number
            )

            if not value.is_integer():
                return None

            return int(value)

        except (
            TypeError,
            ValueError,
        ):

            return None

    # ============================================================

    @classmethod
    def _normalize_numbers(
        cls,
        numbers: Any,
    ) -> List[int]:
        """
        标准化号码列表。

        自动：

        1. 过滤非法号码
        2. 转换为 int
        3. 去重
        4. 排序
        """

        if numbers is None:
            return []

        # --------------------------------------------------------
        # 单个数字
        # --------------------------------------------------------

        if isinstance(
            numbers,
            (int, float),
        ):

            numbers = [
                numbers
            ]

        # --------------------------------------------------------
        # 字符串
        #
        # "08 16 18 24 34"
        # --------------------------------------------------------

        if isinstance(
            numbers,
            str,
        ):

            numbers = (
                numbers
                .replace(",", " ")
                .replace("，", " ")
                .replace("|", " ")
                .split()
            )

        if not isinstance(
            numbers,
            (list, tuple, set),
        ):

            return []

        result = set()

        for number in numbers:

            value = (
                cls._normalize_number(
                    number
                )
            )

            if value is not None:

                result.add(
                    value
                )

        return sorted(
            result
        )

    # ============================================================

    @staticmethod
    def _safe_float(
        value: Any,
        default: float = 0.0,
    ) -> float:
        """
        安全转换 float。
        """

        try:

            return float(
                value
            )

        except (
            TypeError,
            ValueError,
        ):

            return default

    # ============================================================

    @staticmethod
    def _safe_int(
        value: Any,
        default: int = 0,
    ) -> int:
        """
        安全转换 int。
        """

        try:

            return int(
                value
            )

        except (
            TypeError,
            ValueError,
        ):

            return default

    # ============================================================
    # 提取预测号码
    # ============================================================

    def _extract_prediction_numbers(
        self,
        prediction: Any,
    ) -> List[int]:
        """
        从不同预测结构中提取号码。

        支持：

        [8, 16, 18, 24, 34]

        {
            "numbers": [...]
        }

        {
            "prediction": [...]
        }

        {
            "top_numbers": [...]
        }

        [
            {"number": 8, "score": 90},
            {"number": 16, "score": 88}
        ]
        """

        if prediction is None:
            return []

        # --------------------------------------------------------
        # list / tuple / set
        # --------------------------------------------------------

        if isinstance(
            prediction,
            (list, tuple, set),
        ):

            numbers = []

            for item in prediction:

                if isinstance(
                    item,
                    dict,
                ):

                    number = (
                        item.get("number")
                        if item.get("number")
                        is not None
                        else item.get("num")
                    )

                    if number is not None:

                        numbers.append(
                            number
                        )

                elif isinstance(
                    item,
                    (list, tuple),
                ):

                    if len(item) >= 1:

                        numbers.append(
                            item[0]
                        )

                else:

                    numbers.append(
                        item
                    )

            return (
                self._normalize_numbers(
                    numbers
                )
            )

        # --------------------------------------------------------
        # dict
        # --------------------------------------------------------

        if isinstance(
            prediction,
            dict,
        ):

            candidate_keys = [
                "numbers",
                "prediction",
                "predictions",
                "top_numbers",
                "recommended_numbers",
                "selected_numbers",
            ]

            for key in candidate_keys:

                if key in prediction:

                    numbers = (
                        self._extract_prediction_numbers(
                            prediction[key]
                        )
                    )

                    if numbers:

                        return numbers

            # ----------------------------------------------------
            # 单号码
            # ----------------------------------------------------

            number = (
                prediction.get("number")
            )

            if number is None:

                number = (
                    prediction.get("num")
                )

            if number is not None:

                normalized = (
                    self._normalize_number(
                        number
                    )
                )

                if normalized is not None:

                    return [
                        normalized
                    ]

            # ----------------------------------------------------
            # {8: 90, 16: 80}
            # ----------------------------------------------------

            numeric_keys = []

            for key in prediction.keys():

                number = (
                    self._normalize_number(
                        key
                    )
                )

                if number is not None:

                    numeric_keys.append(
                        number
                    )

            if numeric_keys:

                return (
                    self._normalize_numbers(
                        numeric_keys
                    )
                )

        return []

    # ============================================================
    # 提取排序预测
    # ============================================================

    def _extract_ranked_numbers(
        self,
        prediction: Any,
    ) -> List[int]:
        """
        提取带排序的预测号码。

        支持：

        [
            {"number": 8, "score": 95},
            {"number": 16, "score": 90}
        ]

        会按照 score 降序。

        普通号码列表保持原顺序。
        """

        if isinstance(
            prediction,
            dict,
        ):

            for key in [
                "numbers",
                "prediction",
                "predictions",
                "top_numbers",
                "recommended_numbers",
                "selected_numbers",
            ]:

                if key in prediction:

                    return (
                        self._extract_ranked_numbers(
                            prediction[key]
                        )
                    )

            # ----------------------------------------------------
            # {number: score}
            # ----------------------------------------------------

            items = []

            is_score_dict = True

            for key, value in (
                prediction.items()
            ):

                number = (
                    self._normalize_number(
                        key
                    )
                )

                try:

                    score = float(
                        value
                    )

                except (
                    TypeError,
                    ValueError,
                ):

                    is_score_dict = False
                    break

                if number is None:

                    is_score_dict = False
                    break

                items.append(
                    (
                        number,
                        score,
                    )
                )

            if (
                is_score_dict
                and items
            ):

                items.sort(
                    key=lambda x: x[1],
                    reverse=True,
                )

                return [
                    number
                    for number, _ in items
                ]

        # --------------------------------------------------------
        # list / tuple
        # --------------------------------------------------------

        if isinstance(
            prediction,
            (list, tuple),
        ):

            scored = []

            for item in prediction:

                if not isinstance(
                    item,
                    dict,
                ):

                    scored = []
                    break

                number = (
                    item.get("number")
                )

                if number is None:

                    number = (
                        item.get("num")
                    )

                if number is None:

                    scored = []
                    break

                score = (
                    item.get("score")
                )

                if score is None:

                    score = (
                        item.get(
                            "probability"
                        )
                    )

                if score is None:

                    score = (
                        item.get(
                            "value"
                        )
                    )

                if score is None:

                    scored = []
                    break

                normalized = (
                    self._normalize_number(
                        number
                    )
                )

                if normalized is None:

                    continue

                scored.append(
                    (
                        normalized,
                        self._safe_float(
                            score
                        ),
                    )
                )

            if scored:

                scored.sort(
                    key=lambda x: x[1],
                    reverse=True,
                )

                return [
                    number
                    for number, _ in scored
                ]

        # --------------------------------------------------------
        # 普通预测
        # --------------------------------------------------------

        return (
            self._extract_prediction_numbers(
                prediction
            )
        )

    # ============================================================
    # 单模型评价
    # ============================================================

    def evaluate_model(
        self,
        model_name: str,
        prediction: Any,
        actual_numbers: Any,
        top_n: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        评价单个模型。

        返回：

        {
            "model": "bayesian",
            "predicted_numbers": [...],
            "actual_numbers": [...],
            "hit_numbers": [...],
            "hit_count": 3,
            "prediction_count": 5,
            "actual_count": 5,
            "precision": 0.6,
            "recall": 0.6,
            "f1": ...,
            "top_n": 5,
            "top_n_hit_count": 3,
            "top_n_hit_rate": 0.6
        }
        """

        model_name = str(
            model_name
        ).strip().lower()

        predicted = (
            self._extract_ranked_numbers(
                prediction
            )
        )

        actual = (
            self._normalize_numbers(
                actual_numbers
            )
        )

        # --------------------------------------------------------
        # Top-N
        # --------------------------------------------------------

        if top_n is None:

            top_n = self.top_n

        try:

            top_n = max(
                int(top_n),
                1,
            )

        except (
            TypeError,
            ValueError,
        ):

            top_n = self.top_n

        top_predictions = (
            predicted[:top_n]
        )

        # --------------------------------------------------------
        # 命中
        # --------------------------------------------------------

        # --------------------------------------------------------
        # ?????? Top-N ??????????????
        # ??????????????
        # predicted ????????????? Top-N?
        # --------------------------------------------------------

        ranked_number_count = len(predicted)

        evaluated_predictions = top_predictions

        hit_numbers = sorted(
            set(evaluated_predictions)
            & set(actual)
        )

        top_n_hit_numbers = sorted(
            set(top_predictions)
            & set(actual)
        )

        hit_count = len(
            hit_numbers
        )

        prediction_count = len(
            evaluated_predictions
        )

        actual_count = len(
            actual
        )

        top_n_hit_count = len(
            top_n_hit_numbers
        )

        # --------------------------------------------------------
        # Precision
        # --------------------------------------------------------

        if prediction_count > 0:

            precision = (
                hit_count
                / prediction_count
            )

        else:

            precision = 0.0

        # --------------------------------------------------------
        # Recall
        # --------------------------------------------------------

        if actual_count > 0:

            recall = (
                hit_count
                / actual_count
            )

        else:

            recall = 0.0

        # --------------------------------------------------------
        # Top-N Hit Rate
        # --------------------------------------------------------

        denominator = min(
            top_n,
            max(
                actual_count,
                1,
            ),
        )

        if denominator > 0:

            top_n_hit_rate = (
                top_n_hit_count
                / denominator
            )

        else:

            top_n_hit_rate = 0.0

        # --------------------------------------------------------
        # F1
        # --------------------------------------------------------

        if (
            precision + recall
            > 0
        ):

            f1 = (
                2
                * precision
                * recall
                / (
                    precision
                    + recall
                )
            )

        else:

            f1 = 0.0

        return {
            "model": model_name,

            "predicted_numbers": (
                predicted
            ),

            "top_predictions": (
                top_predictions
            ),

            "actual_numbers": (
                actual
            ),

            "hit_numbers": (
                hit_numbers
            ),

            "top_n_hit_numbers": (
                top_n_hit_numbers
            ),

            "hit_count": (
                hit_count
            ),

            "prediction_count": (
                prediction_count
            ),

            # ????????????
            # prediction_count ??????????? Top-N ???
            "ranked_number_count": (
                ranked_number_count
            ),

            "actual_count": (
                actual_count
            ),

            "precision": round(
                precision,
                6,
            ),

            "recall": round(
                recall,
                6,
            ),

            "f1": round(
                f1,
                6,
            ),

            "top_n": top_n,

            "top_n_hit_count": (
                top_n_hit_count
            ),

            "top_n_hit_rate": round(
                top_n_hit_rate,
                6,
            ),

            "evaluated_at": (
                datetime.now().isoformat(
                    timespec="seconds"
                )
            ),
        }

    # ============================================================
    # 评价所有模型
    # ============================================================

    def evaluate(
        self,
        predictions: Dict[str, Any],
        actual_numbers: Any,
        issue: Optional[str] = None,
        draw_date: Optional[str] = None,
        top_n: Optional[int] = None,
        save: bool = True,
    ) -> Dict[str, Any]:
        """
        评价一整期所有模型。

        predictions：

        {
            "hot": [...],
            "trend": [...],
            "bayesian": [...],
            "monte_carlo": [...]
        }

        save=True 时：

            1. 加入内存 history
            2. 如果存在 Repository，
               同时写入 SQLite
        """

        if not isinstance(
            predictions,
            dict,
        ):

            raise TypeError(
                "predictions 必须是 dict"
            )

        actual = (
            self._normalize_numbers(
                actual_numbers
            )
        )

        model_results = {}


        for (
            model_name,
            prediction,
        ) in predictions.items():

            normalized_name = str(
                model_name
            ).strip().lower()

            # ----------------------------------------------------
            # 过滤候选阶段结果和明确错误结果
            # 必须放在 evaluate_model() 调用之前
            # ----------------------------------------------------

            if isinstance(prediction, dict):

                if (
                    prediction.get("status")
                    == "candidate_stage"
                ):
                    continue

                if prediction.get("error"):
                    continue

            # ----------------------------------------------------
            # 过滤无法提取出号码的预测结果
            # ----------------------------------------------------

            if not self._extract_ranked_numbers(
                prediction
            ):
                continue

            # ----------------------------------------------------
            # 原有模型评价逻辑
            # ----------------------------------------------------

            result = (
                self.evaluate_model(
                    model_name=normalized_name,
                    prediction=prediction,
                    actual_numbers=actual,
                    top_n=top_n,
                )
            )

            model_results[
                normalized_name
            ] = result


            model_results[
                normalized_name
            ] = result

        record = {
            "issue": issue,

            "draw_date": draw_date,

            "actual_numbers": (
                actual
            ),

            "model_results": (
                model_results
            ),

            "model_count": len(
                model_results
            ),

            "created_at": (
                datetime.now().isoformat(
                    timespec="seconds"
                )
            ),

            "version": self.version,
        }

        # ========================================================
        # 保存
        # ========================================================

        if save:

            record_copy = deepcopy(
                record
            )

            # ----------------------------------------------------
            # 1. 内存 history
            # ----------------------------------------------------

            self.history.append(
                record_copy
            )

            # ----------------------------------------------------
            # 2. Repository
            # ----------------------------------------------------

            if self._has_repository():

                try:

                    record_id = (
                        self.repository.save_record(
                            record
                        )
                    )

                    # 保存 Repository ID
                    record["id"] = (
                        record_id
                    )

                    # 同步内存 history 中的 ID
                    self.history[-1][
                        "id"
                    ] = record_id

                except Exception:
                    # Repository 失败时，
                    # 内存学习记录仍然保留。
                    pass

        return deepcopy(
            record
        )

    # ============================================================
    # 获取模型历史表现
    # ============================================================

    def get_model_history(
        self,
        model_name: str,
    ) -> List[
        Dict[str, Any]
    ]:
        """
        获取指定模型历史表现。

        优先使用当前 Engine history。

        如果当前 history 为空，
        且存在 Repository，
        则从 Repository 加载。
        """

        model_name = str(
            model_name
        ).strip().lower()

        history_source = self.history

        # --------------------------------------------------------
        # Engine history 为空时，
        # 尝试 Repository。
        # --------------------------------------------------------

        if (
            not history_source
            and self._has_repository()
        ):

            history_source = (
                self._load_repository_history()
            )

        results = []

        for record in history_source:

            if not isinstance(
                record,
                dict,
            ):

                continue

            model_results = (
                record.get(
                    "model_results",
                    {}
                )
            )

            if not isinstance(
                model_results,
                dict,
            ):

                continue

            if (
                model_name
                not in model_results
            ):

                continue

            result = deepcopy(
                model_results[
                    model_name
                ]
            )

            if not isinstance(
                result,
                dict,
            ):

                continue

            result["issue"] = (
                record.get(
                    "issue"
                )
            )

            result["draw_date"] = (
                record.get(
                    "draw_date"
                )
            )

            results.append(
                result
            )

        return results

    # ============================================================
    # 统计单模型
    # ============================================================

    def summarize_model(
        self,
        model_name: str,
    ) -> Dict[str, Any]:
        """
        计算模型长期表现。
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
                "stability": 0.0,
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

        average_hits = mean(
            hit_counts
        )

        # --------------------------------------------------------
        # 稳定性
        #
        # 1 - 标准差 / (平均值 + 1)
        # --------------------------------------------------------

        if periods > 1:

            std = pstdev(
                hit_counts
            )

        else:

            std = 0.0

        stability = (
            1.0
            - (
                std
                / (
                    average_hits
                    + 1.0
                )
            )
        )

        stability = max(
            min(
                stability,
                1.0,
            ),
            0.0,
        )

        return {
            "model": model_name,

            "periods": periods,

            "total_hits": sum(
                hit_counts
            ),

            "average_hits": round(
                average_hits,
                6,
            ),

            "max_hits": max(
                hit_counts
            ),

            "min_hits": min(
                hit_counts
            ),

            "average_precision": round(
                mean(precisions),
                6,
            ),

            "average_recall": round(
                mean(recalls),
                6,
            ),

            "average_f1": round(
                mean(f1_scores),
                6,
            ),

            "average_top_n_hit_rate": (
                round(
                    mean(top_n_rates),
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

            "stability": round(
                stability,
                6,
            ),
        }

    # ============================================================
    # 获取所有模型统计
    # ============================================================

    def summarize_all_models(
        self,
    ) -> Dict[
        str,
        Dict[str, Any]
    ]:
        """
        获取所有模型长期表现。
        """

        model_names = set()

        history_source = (
            self.history
        )

        if (
            not history_source
            and self._has_repository()
        ):

            history_source = (
                self._load_repository_history()
            )

        for record in history_source:

            if not isinstance(
                record,
                dict,
            ):

                continue

            model_results = (
                record.get(
                    "model_results",
                    {}
                )
            )

            if isinstance(
                model_results,
                dict,
            ):

                model_names.update(
                    str(name)
                    .strip()
                    .lower()
                    for name
                    in model_results.keys()
                )

        summaries = {}

        for model_name in sorted(
            model_names
        ):

            summaries[
                model_name
            ] = (
                self.summarize_model(
                    model_name
                )
            )

        return summaries

    # ============================================================
    # 模型排行榜
    # ============================================================

    def rank_models(
        self,
        metric: str = "average_f1",
    ) -> List[
        Dict[str, Any]
    ]:
        """
        按指定指标对模型排序。

        默认：

            average_f1

        注意：

            这里只是表现排序，
            不修改模型权重。
        """

        summaries = (
            self.summarize_all_models()
        )

        ranking = list(
            summaries.values()
        )

        ranking.sort(
            key=lambda item:
                self._safe_float(
                    item.get(
                        metric,
                        0.0,
                    )
                ),
            reverse=True,
        )

        for rank, item in enumerate(
            ranking,
            start=1,
        ):

            item["rank"] = rank

        return ranking

    # ============================================================
    # 最近 N 期
    # ============================================================

    def recent_history(
        self,
        periods: int = 10,
    ) -> List[
        Dict[str, Any]
    ]:
        """
        获取最近N期学习记录。
        """

        try:

            periods = max(
                int(periods),
                1,
            )

        except (
            TypeError,
            ValueError,
        ):

            periods = 10

        history_source = (
            self.history
        )

        if (
            not history_source
            and self._has_repository()
        ):

            history_source = (
                self._load_repository_history()
            )

        return deepcopy(
            history_source[
                -periods:
            ]
        )

    # ============================================================
    # 最近模型表现
    # ============================================================

    def recent_model_performance(
        self,
        model_name: str,
        periods: int = 10,
    ) -> Dict[str, Any]:
        """
        获取模型最近N期表现。
        """

        model_name = str(
            model_name
        ).strip().lower()

        history = (
            self.get_model_history(
                model_name
            )
        )

        try:

            periods = max(
                int(periods),
                1,
            )

        except (
            TypeError,
            ValueError,
        ):

            periods = 10

        history = history[
            -periods:
        ]

        if not history:

            return {
                "model": model_name,
                "periods": 0,
                "average_hits": 0.0,
                "average_f1": 0.0,
                "average_top_n_hit_rate": 0.0,
            }

        return {
            "model": model_name,

            "periods": len(
                history
            ),

            "average_hits": round(
                mean(
                    self._safe_int(
                        item.get(
                            "hit_count",
                            0,
                        )
                    )
                    for item in history
                ),
                6,
            ),

            "average_f1": round(
                mean(
                    self._safe_float(
                        item.get(
                            "f1",
                            0.0,
                        )
                    )
                    for item in history
                ),
                6,
            ),

            "average_top_n_hit_rate": (
                round(
                    mean(
                        self._safe_float(
                            item.get(
                                "top_n_hit_rate",
                                0.0,
                            )
                        )
                        for item in history
                    ),
                    6,
                )
            ),
        }

    # ============================================================
    # 导出
    # ============================================================

    def export_history(
        self,
    ) -> List[
        Dict[str, Any]
    ]:
        """
        导出全部历史记录。
        """

        history_source = (
            self.history
        )

        if (
            not history_source
            and self._has_repository()
        ):

            history_source = (
                self._load_repository_history()
            )

        return deepcopy(
            history_source
        )

    # ============================================================

    def export_summary(
        self,
    ) -> Dict[
        str,
        Any
    ]:
        """
        导出完整学习摘要。
        """

        history = (
            self.export_history()
        )

        return {
            "version": self.version,

            "total_periods": len(
                history
            ),

            "models": (
                self.summarize_all_models()
            ),

            "ranking": (
                self.rank_models()
            ),
        }

    # ============================================================
    # 清空
    # ============================================================

    def clear_history(
        self,
    ):
        """
        清空学习记录。

        如果存在 Repository，
        同时清空数据库。
        """

        self.history.clear()

        if self._has_repository():

            try:

                self.repository.clear()

            except Exception:

                pass

    # ============================================================
    # 状态
    # ============================================================

    def status(
        self,
    ) -> Dict[
        str,
        Any
    ]:
        """
        返回 Learning Engine 状态。
        """

        history = (
            self.export_history()
        )

        return {
            "version": self.version,

            "history_periods": len(
                history
            ),

            "models": len(
                self.summarize_all_models()
            ),

            "top_n": self.top_n,
        }
