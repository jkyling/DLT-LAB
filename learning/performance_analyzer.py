"""
DLT-LAB V5
Performance Analyzer V1.0

职责
------------------------------------------------------------
1. 从 LearningRepository 读取历史模型表现
2. 分析模型长期表现
3. 分析模型近期表现
4. 分析模型稳定性
5. 分析模型表现趋势
6. 计算综合 Performance Score
7. 为 Adaptive Weight 提供标准化数据

设计原则
------------------------------------------------------------
Learning Repository
        ↓
Performance Analyzer
        ↓
Model Performance Profile
        ↓
Adaptive Weight

注意：
------------------------------------------------------------
本模块只分析模型表现，不直接修改模型权重。
"""

from __future__ import annotations

import math
from typing import Any, Dict, List


class PerformanceAnalyzer:
    """
    模型表现分析器。

    核心指标：

        Long-term Performance
        Recent Performance
        Stability
        Trend
        Sample Confidence

    最终形成：

        performance_score
    """

    VERSION = "1.0.0"

    def __init__(
        self,
        repository,
        recent_window: int = 20,
        trend_window: int = 10,
    ):
        """
        参数
        --------------------------------------------------------
        repository:
            LearningRepository 实例

        recent_window:
            近期表现窗口，默认20期

        trend_window:
            趋势计算窗口，默认10期
        """

        if repository is None:
            raise ValueError(
                "repository 不能为空"
            )

        self.repository = repository

        self.version = self.VERSION

        self.recent_window = max(
            int(recent_window),
            1,
        )

        self.trend_window = max(
            int(trend_window),
            2,
        )

    # ============================================================
    # 公共接口
    # ============================================================

    def analyze_model(
        self,
        model_name: str,
    ) -> Dict[str, Any]:
        """
        分析单个模型。

        返回模型完整表现画像。
        """

        model_name = (
            str(model_name)
            .strip()
            .lower()
        )

        history = (
            self.repository.get_model_history(
                model_name
            )
        )

        if not history:
            return self._empty_profile(
                model_name
            )

        # --------------------------------------------------------
        # 提取历史指标
        # --------------------------------------------------------

        hit_scores = [
            self._safe_float(
                item.get(
                    "hit_count",
                    0,
                )
            )
            for item in history
        ]

        precision_scores = [
            self._safe_float(
                item.get(
                    "precision",
                    0,
                )
            )
            for item in history
        ]

        recall_scores = [
            self._safe_float(
                item.get(
                    "recall",
                    0,
                )
            )
            for item in history
        ]

        f1_scores = [
            self._safe_float(
                item.get(
                    "f1",
                    0,
                )
            )
            for item in history
        ]

        top_n_scores = [
            self._safe_float(
                item.get(
                    "top_n_hit_rate",
                    0,
                )
            )
            for item in history
        ]

        periods = len(
            history
        )

        # --------------------------------------------------------
        # 长期表现
        # --------------------------------------------------------

        long_term = self._average(
            f1_scores
        )

        long_precision = self._average(
            precision_scores
        )

        long_recall = self._average(
            recall_scores
        )

        long_top_n = self._average(
            top_n_scores
        )

        average_hits = self._average(
            hit_scores
        )

        # --------------------------------------------------------
        # 近期表现
        # --------------------------------------------------------

        recent_history = history[
            -self.recent_window:
        ]

        recent_f1 = self._average(
            [
                self._safe_float(
                    item.get(
                        "f1",
                        0,
                    )
                )
                for item in recent_history
            ]
        )

        recent_precision = self._average(
            [
                self._safe_float(
                    item.get(
                        "precision",
                        0,
                    )
                )
                for item in recent_history
            ]
        )

        recent_recall = self._average(
            [
                self._safe_float(
                    item.get(
                        "recall",
                        0,
                    )
                )
                for item in recent_history
            ]
        )

        recent_top_n = self._average(
            [
                self._safe_float(
                    item.get(
                        "top_n_hit_rate",
                        0,
                    )
                )
                for item in recent_history
            ]
        )

        recent_hits = self._average(
            [
                self._safe_float(
                    item.get(
                        "hit_count",
                        0,
                    )
                )
                for item in recent_history
            ]
        )

        # --------------------------------------------------------
        # 稳定性
        # --------------------------------------------------------

        stability = (
            self._calculate_stability(
                f1_scores
            )
        )

        # --------------------------------------------------------
        # 趋势
        # --------------------------------------------------------

        trend = (
            self._calculate_trend(
                f1_scores,
                self.trend_window,
            )
        )

        # --------------------------------------------------------
        # 命中期数
        # --------------------------------------------------------

        hit_periods = sum(
            1
            for value in hit_scores
            if value > 0
        )

        hit_period_rate = (
            hit_periods / periods
            if periods > 0
            else 0.0
        )

        # --------------------------------------------------------
        # 样本置信度
        # --------------------------------------------------------

        confidence = (
            self._calculate_confidence(
                periods
            )
        )

        # --------------------------------------------------------
        # 综合 Performance Score
        # --------------------------------------------------------

        performance_score = (
            self._calculate_performance_score(
                long_term=long_term,
                recent_term=recent_f1,
                stability=stability,
                trend=trend,
                confidence=confidence,
            )
        )

        return {
            "model": model_name,

            "version": self.version,

            "periods": periods,

            # ----------------------------------------------------
            # 长期表现
            # ----------------------------------------------------

            "long_term_f1": round(
                long_term,
                6,
            ),

            "long_term_precision": round(
                long_precision,
                6,
            ),

            "long_term_recall": round(
                long_recall,
                6,
            ),

            "long_term_top_n_hit_rate": round(
                long_top_n,
                6,
            ),

            "long_term_average_hits": round(
                average_hits,
                6,
            ),

            # ----------------------------------------------------
            # 近期表现
            # ----------------------------------------------------

            "recent_periods": len(
                recent_history
            ),

            "recent_f1": round(
                recent_f1,
                6,
            ),

            "recent_precision": round(
                recent_precision,
                6,
            ),

            "recent_recall": round(
                recent_recall,
                6,
            ),

            "recent_top_n_hit_rate": round(
                recent_top_n,
                6,
            ),

            "recent_average_hits": round(
                recent_hits,
                6,
            ),

            # ----------------------------------------------------
            # 稳定性
            # ----------------------------------------------------

            "stability": round(
                stability,
                6,
            ),

            # ----------------------------------------------------
            # 趋势
            # ----------------------------------------------------

            "trend": round(
                trend,
                6,
            ),

            "trend_label": self._trend_label(
                trend
            ),

            # ----------------------------------------------------
            # 命中
            # ----------------------------------------------------

            "hit_periods": hit_periods,

            "hit_period_rate": round(
                hit_period_rate,
                6,
            ),

            # ----------------------------------------------------
            # 样本
            # ----------------------------------------------------

            "confidence": round(
                confidence,
                6,
            ),

            # ----------------------------------------------------
            # 综合表现
            # ----------------------------------------------------

            "performance_score": round(
                performance_score,
                6,
            ),
        }

    # ============================================================
    # 分析全部模型
    # ============================================================

    def analyze_all_models(
        self,
    ) -> Dict[
        str,
        Dict[str, Any]
    ]:
        """
        分析数据库中的全部模型。
        """

        models = (
            self.repository.get_model_names()
        )

        result = {}

        for model_name in models:

            result[model_name] = (
                self.analyze_model(
                    model_name
                )
            )

        return result

    # ============================================================
    # 模型排名
    # ============================================================

    def rank_models(
        self,
    ) -> List[
        Dict[str, Any]
    ]:
        """
        按 performance_score 排名。
        """

        profiles = (
            self.analyze_all_models()
        )

        ranking = list(
            profiles.values()
        )

        ranking.sort(
            key=lambda item: self._safe_float(
                item.get(
                    "performance_score",
                    0,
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
    # 最近窗口表现
    # ============================================================

    def recent_model_performance(
        self,
        model_name: str,
    ) -> Dict[str, Any]:
        """
        返回模型近期表现。
        """

        profile = self.analyze_model(
            model_name
        )

        return {
            "model": profile[
                "model"
            ],

            "periods": profile[
                "recent_periods"
            ],

            "f1": profile[
                "recent_f1"
            ],

            "precision": profile[
                "recent_precision"
            ],

            "recall": profile[
                "recent_recall"
            ],

            "top_n_hit_rate": profile[
                "recent_top_n_hit_rate"
            ],

            "average_hits": profile[
                "recent_average_hits"
            ],
        }

    # ============================================================
    # 稳定性计算
    # ============================================================

    @staticmethod
    def _calculate_stability(
        values: List[float],
    ) -> float:
        """
        使用变异系数衡量稳定性。

        CV = std / mean

        stability = 1 / (1 + CV)

        越接近1越稳定。
        """

        if not values:
            return 0.0

        mean = (
            sum(values)
            / len(values)
        )

        if mean <= 0:
            return 0.0

        variance = (
            sum(
                (
                    value - mean
                ) ** 2
                for value in values
            )
            / len(values)
        )

        std = math.sqrt(
            variance
        )

        cv = std / mean

        stability = (
            1.0
            / (
                1.0 + cv
            )
        )

        return max(
            0.0,
            min(
                stability,
                1.0,
            ),
        )

    # ============================================================
    # 趋势计算
    # ============================================================

    @staticmethod
    def _calculate_trend(
        values: List[float],
        trend_window: int = 10,
    ) -> float:
        """
        计算模型表现趋势。

        参数
        --------------------------------------------------------
        values:
            按时间顺序排列的历史表现数据。

        trend_window:
            用于计算趋势的窗口大小。
            默认10期。

        返回
        --------------------------------------------------------
        [-1, 1]

            > 0 ：表现改善
            < 0 ：表现下降
            = 0 ：基本稳定

        设计
        --------------------------------------------------------
        将历史数据分成：

            previous period
                    ↓
            recent period

        比较两个阶段的平均表现。
        """

        if not values:
            return 0.0

        if len(values) < 2:
            return 0.0

        # --------------------------------------------------------
        # 清洗窗口参数
        # --------------------------------------------------------

        try:

            trend_window = int(
                trend_window
            )

        except (
            TypeError,
            ValueError,
        ):

            trend_window = 10

        trend_window = max(
            trend_window,
            1,
        )

        # --------------------------------------------------------
        # 实际窗口不能超过历史长度
        # --------------------------------------------------------

        window = min(
            trend_window,
            len(values),
        )

        # --------------------------------------------------------
        # 最近阶段
        # --------------------------------------------------------

        recent = values[
            -window:
        ]

        # --------------------------------------------------------
        # 前一个阶段
        # --------------------------------------------------------

        if len(values) > window:

            previous_start = max(
                0,
                len(values)
                - 2 * window,
            )

            previous_end = (
                len(values)
                - window
            )

            previous = values[
                previous_start:
                previous_end
            ]

        else:

            # 历史数据不足两个完整窗口时，
            # 使用前半段作为比较基准。

            half = max(
                1,
                len(values) // 2,
            )

            previous = values[
                :half
            ]

        # --------------------------------------------------------
        # 防止空数据
        # --------------------------------------------------------

        if not previous:
            return 0.0

        # --------------------------------------------------------
        # 计算两个阶段平均值
        # --------------------------------------------------------

        recent_avg = (
            sum(
                float(value)
                for value in recent
            )
            / len(recent)
        )

        previous_avg = (
            sum(
                float(value)
                for value in previous
            )
            / len(previous)
        )

        # --------------------------------------------------------
        # 相对变化
        # --------------------------------------------------------

        denominator = max(
            abs(previous_avg),
            0.01,
        )

        trend = (
            recent_avg
            - previous_avg
        ) / denominator

        # --------------------------------------------------------
        # 限制范围
        # --------------------------------------------------------

        trend = max(
            -1.0,
            min(
                trend,
                1.0,
            ),
        )

        return trend

    # ============================================================
    # 样本置信度
    # ============================================================

    @staticmethod
    def _calculate_confidence(
        periods: int,
    ) -> float:
        """
        样本置信度。

        使用指数增长：

            confidence =
                1 - exp(-periods / 20)

        不会因为样本少而过度相信模型。
        """

        if periods <= 0:
            return 0.0

        confidence = (
            1.0
            - math.exp(
                -periods / 20.0
            )
        )

        return max(
            0.0,
            min(
                confidence,
                1.0,
            ),
        )

    # ============================================================
    # 综合 Performance Score
    # ============================================================

    @staticmethod
    def _calculate_performance_score(
        long_term: float,
        recent_term: float,
        stability: float,
        trend: float,
        confidence: float,
    ) -> float:
        """
        综合 Performance Score。

        当前基础权重：

            长期能力       35%
            近期能力       30%
            稳定性         15%
            趋势           10%
            样本置信度     10%

        注意：

        trend 范围为 [-1, 1]

        先转换为：

        trend_score [0, 1]
        """

        trend_score = (
            trend + 1.0
        ) / 2.0

        raw_score = (

            long_term * 0.35

            + recent_term * 0.30

            + stability * 0.15

            + trend_score * 0.10

            + confidence * 0.10
        )

        return max(
            0.0,
            min(
                raw_score,
                1.0,
            ),
        )

    # ============================================================
    # 趋势标签
    # ============================================================

    @staticmethod
    def _trend_label(
        trend: float,
    ) -> str:

        if trend >= 0.10:
            return "improving"

        if trend <= -0.10:
            return "declining"

        return "stable"

    # ============================================================
    # 空模型
    # ============================================================

    @staticmethod
    def _empty_profile(
        model_name: str,
    ) -> Dict[str, Any]:

        return {
            "model": model_name,

            "version": (
                PerformanceAnalyzer.VERSION
            ),

            "periods": 0,

            "long_term_f1": 0.0,

            "long_term_precision": 0.0,

            "long_term_recall": 0.0,

            "long_term_top_n_hit_rate": 0.0,

            "long_term_average_hits": 0.0,

            "recent_periods": 0,

            "recent_f1": 0.0,

            "recent_precision": 0.0,

            "recent_recall": 0.0,

            "recent_top_n_hit_rate": 0.0,

            "recent_average_hits": 0.0,

            "stability": 0.0,

            "trend": 0.0,

            "trend_label": "unknown",

            "hit_periods": 0,

            "hit_period_rate": 0.0,

            "confidence": 0.0,

            "performance_score": 0.0,
        }

    # ============================================================
    # 平均值
    # ============================================================

    @staticmethod
    def _average(
        values: List[float],
    ) -> float:

        if not values:
            return 0.0

        return (
            sum(values)
            / len(values)
        )

    # ============================================================
    # 安全浮点转换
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