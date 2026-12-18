"""
DLT-LAB V5.0
Number Scorer

职责：
------------------------------------------------------------
对大乐透前区 1~35、后区 1~12 进行统一号码评分。

数据流：

Feature / Predictor
        ↓
各模型评分
        ↓
Model Fusion
        ↓
Probability Engine
        ↓
Adaptive Weight
        ↓
Number Scorer
        ↓
前区号码评分 / 后区号码评分
        ↓
Scheme Generator

设计原则：
------------------------------------------------------------
1. 不直接生成随机号码
2. 不修改已有模型
3. 支持外部模型评分注入
4. 支持模型权重
5. 支持概率评分
6. 支持最终归一化
7. 支持前区 / 后区独立评分
8. 保留扩展接口
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional


@dataclass
class NumberScore:
    """
    单个号码的最终评分。
    """

    number: int

    score: float

    probability: float = 0.0

    model_scores: Dict[str, float] = field(
        default_factory=dict
    )

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "number": self.number,
            "score": self.score,
            "probability": self.probability,
            "model_scores": dict(
                self.model_scores
            ),
            "metadata": dict(
                self.metadata
            ),
        }


class NumberScorer:
    """
    大乐透号码综合评分器。
    """

    FRONT_MIN = 1
    FRONT_MAX = 35

    BACK_MIN = 1
    BACK_MAX = 12

    DEFAULT_MODEL_WEIGHT = 1.0

    def __init__(
        self,
        model_weights: Optional[
            Dict[str, float]
        ] = None,
        probability_weight: float = 0.0,
        normalize: bool = True,
    ):
        """
        参数：

        model_weights:
            各模型权重。

        probability_weight:
            外部概率引擎结果所占权重。

        normalize:
            是否把最终评分归一化到 0~100。
        """

        self.model_weights = (
            dict(model_weights)
            if model_weights
            else {}
        )

        self.probability_weight = float(
            probability_weight
        )

        self.normalize = bool(
            normalize
        )

    # ============================================================
    # 主入口
    # ============================================================

    def score_numbers(
        self,
        model_scores: Optional[
            Dict[str, Any]
        ] = None,
        probabilities: Optional[
            Dict[int, float]
        ] = None,
        area: str = "front",
    ) -> List[NumberScore]:
        """
        对一个区域的全部号码评分。

        model_scores 支持：

        {
            "hotcold": {
                1: 80,
                2: 60,
                ...
            },
            "omission": {
                1: 70,
                ...
            }
        }

        probabilities：

        {
            1: 0.08,
            2: 0.05,
            ...
        }
        """

        area = self._normalize_area(
            area
        )

        numbers = self._get_numbers(
            area
        )

        model_scores = (
            model_scores
            if model_scores is not None
            else {}
        )

        probabilities = (
            probabilities
            if probabilities is not None
            else {}
        )

        results = []

        for number in numbers:

            per_model = (
                self._get_number_model_scores(
                    number,
                    model_scores,
                )
            )

            model_score = (
                self._weighted_model_score(
                    per_model
                )
            )

            probability = self._safe_float(
                probabilities.get(
                    number,
                    0.0,
                )
            )

            final_score = (
                self._combine_score(
                    model_score=model_score,
                    probability=probability,
                )
            )

            results.append(
                NumberScore(
                    number=number,
                    score=final_score,
                    probability=probability,
                    model_scores=per_model,
                    metadata={
                        "area": area,
                    },
                )
            )

        if self.normalize:

            self._normalize_results(
                results
            )

        results.sort(
            key=lambda item: (
                item.score,
                item.probability,
            ),
            reverse=True,
        )

        return results

    # ============================================================
    # 分别评分
    # ============================================================

    def score_front(
        self,
        model_scores: Optional[
            Dict[str, Any]
        ] = None,
        probabilities: Optional[
            Dict[int, float]
        ] = None,
    ) -> List[NumberScore]:

        return self.score_numbers(
            model_scores=model_scores,
            probabilities=probabilities,
            area="front",
        )

    def score_back(
        self,
        model_scores: Optional[
            Dict[str, Any]
        ] = None,
        probabilities: Optional[
            Dict[int, float]
        ] = None,
    ) -> List[NumberScore]:

        return self.score_numbers(
            model_scores=model_scores,
            probabilities=probabilities,
            area="back",
        )

    # ============================================================
    # 获取区域号码
    # ============================================================

    def _get_numbers(
        self,
        area: str,
    ) -> List[int]:

        if area == "front":

            return list(
                range(
                    self.FRONT_MIN,
                    self.FRONT_MAX + 1,
                )
            )

        return list(
            range(
                self.BACK_MIN,
                self.BACK_MAX + 1,
            )
        )

    # ============================================================
    # 获取某号码各模型评分
    # ============================================================

    def _get_number_model_scores(
        self,
        number: int,
        model_scores: Dict[str, Any],
    ) -> Dict[str, float]:

        result = {}

        for model_name, values in (
            model_scores.items()
        ):

            value = self._extract_number_value(
                values,
                number,
            )

            if value is None:
                continue

            result[str(model_name)] = (
                self._safe_float(value)
            )

        return result

    # ============================================================
    # 从不同数据结构提取号码评分
    # ============================================================

    def _extract_number_value(
        self,
        values: Any,
        number: int,
    ) -> Optional[float]:

        if values is None:
            return None

        # --------------------------------------------------------
        # dict
        # --------------------------------------------------------

        if isinstance(
            values,
            dict,
        ):

            if number in values:
                return values[number]

            string_key = str(
                number
            )

            if string_key in values:
                return values[string_key]

            # 常见字段
            for key in (
                "scores",
                "number_scores",
                "probabilities",
                "values",
            ):

                nested = values.get(
                    key
                )

                if isinstance(
                    nested,
                    dict,
                ):

                    if number in nested:
                        return nested[number]

                    if string_key in nested:
                        return nested[
                            string_key
                        ]

            return None

        # --------------------------------------------------------
        # list / tuple
        # --------------------------------------------------------

        if isinstance(
            values,
            (list, tuple),
        ):

            # 两种常见格式：
            #
            # [score1, score2, ...]
            #
            # [{"number": 1, "score": 80}, ...]

            if len(values) == 0:
                return None

            first = values[0]

            if isinstance(
                first,
                dict,
            ):

                for item in values:

                    if item.get(
                        "number"
                    ) == number:

                        for key in (
                            "score",
                            "value",
                            "probability",
                        ):

                            if key in item:
                                return item[key]

                return None

            index = number - 1

            if (
                0
                <=
                index
                <
                len(values)
            ):

                return values[index]

        # --------------------------------------------------------
        # 单个数值
        # --------------------------------------------------------

        if isinstance(
            values,
            (int, float),
        ):

            return float(
                values
            )

        return None

    # ============================================================
    # 模型加权
    # ============================================================

    def _weighted_model_score(
        self,
        model_scores: Dict[str, float],
    ) -> float:

        if not model_scores:
            return 0.0

        numerator = 0.0
        denominator = 0.0

        for model_name, score in (
            model_scores.items()
        ):

            weight = self.model_weights.get(
                model_name,
                self.DEFAULT_MODEL_WEIGHT,
            )

            weight = max(
                0.0,
                float(weight),
            )

            numerator += (
                score
                *
                weight
            )

            denominator += weight

        if denominator <= 0:
            return 0.0

        return (
            numerator
            /
            denominator
        )

    # ============================================================
    # 模型 + 概率
    # ============================================================

    def _combine_score(
        self,
        model_score: float,
        probability: float,
    ) -> float:

        probability_score = (
            self._probability_to_score(
                probability
            )
        )

        if self.probability_weight <= 0:

            return self._clamp(
                model_score,
                0.0,
                100.0,
            )

        weight = self._clamp(
            self.probability_weight,
            0.0,
            1.0,
        )

        result = (
            model_score
            *
            (1.0 - weight)
            +
            probability_score
            *
            weight
        )

        return self._clamp(
            result,
            0.0,
            100.0,
        )

    # ============================================================
    # 概率转评分
    # ============================================================

    def _probability_to_score(
        self,
        probability: float,
    ) -> float:

        probability = max(
            0.0,
            probability,
        )

        if probability <= 1.0:

            return self._clamp(
                probability * 100.0,
                0.0,
                100.0,
            )

        # 如果外部已经传入0~100
        return self._clamp(
            probability,
            0.0,
            100.0,
        )

    # ============================================================
    # 归一化
    # ============================================================

    def _normalize_results(
        self,
        results: List[NumberScore],
    ) -> None:

        if not results:
            return

        scores = [
            item.score
            for item in results
        ]

        minimum = min(
            scores
        )

        maximum = max(
            scores
        )

        if maximum == minimum:

            for item in results:

                item.score = 50.0

            return

        for item in results:

            item.score = (
                (
                    item.score
                    -
                    minimum
                )
                /
                (
                    maximum
                    -
                    minimum
                )
                *
                100.0
            )

            item.score = round(
                item.score,
                6,
            )

    # ============================================================
    # 工具
    # ============================================================

    @staticmethod
    def _normalize_area(
        area: str,
    ) -> str:

        area = str(
            area
        ).lower().strip()

        if area in (
            "front",
            "前区",
            "front_area",
        ):
            return "front"

        if area in (
            "back",
            "后区",
            "back_area",
        ):
            return "back"

        raise ValueError(
            f"不支持的区域: {area}"
        )

    @staticmethod
    def _safe_float(
        value: Any,
    ) -> float:

        try:

            return float(
                value
            )

        except (
            TypeError,
            ValueError,
        ):

            return 0.0

    @staticmethod
    def _clamp(
        value: float,
        minimum: float,
        maximum: float,
    ) -> float:

        return max(
            minimum,
            min(
                maximum,
                float(value),
            ),
        )

    # ============================================================
    # TOP N
    # ============================================================

    def top_front(
        self,
        n: int = 5,
        model_scores=None,
        probabilities=None,
    ) -> List[NumberScore]:

        if n <= 0:
            return []

        return self.score_front(
            model_scores,
            probabilities,
        )[:n]

    def top_back(
        self,
        n: int = 2,
        model_scores=None,
        probabilities=None,
    ) -> List[NumberScore]:

        if n <= 0:
            return []

        return self.score_back(
            model_scores,
            probabilities,
        )[:n]

    # ============================================================
    # 输出字典
    # ============================================================

    def score_to_dict(
        self,
        results: Iterable[NumberScore],
    ) -> List[Dict[str, Any]]:

        return [
            item.to_dict()
            for item in results
        ]