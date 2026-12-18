"""
DLT-LAB V5.2
Probability Engine

模型评分
    ↓
相对概率
    ↓
模型支持度
    ↓
Number Profile

注意：

这里的 probability 是：

Model Relative Probability
模型相对概率

不是：
下一期开奖真实中奖概率。
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


class ProbabilityEngine:
    """DLT-LAB V5.2 概率引擎"""

    VERSION = "1.0.0"

    def __init__(self, lottery_config=None):
        self.lottery_config = lottery_config or {}

    # ============================================================
    # 安全数字转换
    # ============================================================

    @staticmethod
    def _safe_float(value, default=None):
        try:
            value = float(value)

            if not math.isfinite(value):
                return default

            return value

        except (TypeError, ValueError):
            return default

    # ============================================================
    # 提取 score
    # ============================================================

    def _extract_score(self, item):
        """
        从不同模型结果结构中提取 score。

        支持：

            0.8

            {
                "score": 0.8
            }

            {
                "final_score": 0.8
            }

            {
                "fused_score": 0.8
            }

            {
                "value": 0.8
            }
        """

        if isinstance(item, (int, float)):
            return self._safe_float(item)

        if isinstance(item, dict):

            for key in (
                "score",
                "final_score",
                "fused_score",
                "value",
            ):

                if key not in item:
                    continue

                score = self._safe_float(
                    item.get(key)
                )

                if score is not None:
                    return score

        return None

    # ============================================================
    # 提取 support models
    # ============================================================

    @staticmethod
    def _extract_support_models(item):
        """
        提取支持当前号码的模型名称。
        """

        if not isinstance(item, dict):
            return []

        models = (
            item.get("support_models")
            or item.get("models")
            or []
        )

        if isinstance(models, str):
            models = [models]

        if not isinstance(
            models,
            (list, tuple, set),
        ):
            return []

        result = []

        for model in models:

            if model is None:
                continue

            name = str(model).strip()

            if name and name not in result:
                result.append(name)

        return result

    # ============================================================
    # 提取号码
    # ============================================================

    @staticmethod
    def _extract_number(key, item):
        """
        提取号码。

        优先：

            item["number"]

        其次：

            item["num"]

        最后：

            dict key
        """

        number = key

        if isinstance(item, dict):

            value = item.get("number")

            if value is None:
                value = item.get("num")

            if value is not None:
                number = value

        try:

            number = float(number)

            if not math.isfinite(number):
                return None

            if number.is_integer():
                return int(number)

            return number

        except (TypeError, ValueError):
            return None

    # ============================================================
    # 标准化 score
    # ============================================================

    def normalize_scores(self, scores):
        """
        将号码 score 转换成相对概率。

        特点：

        1. 非法号码忽略
        2. 非法 score 按 0 处理
        3. 负分归零
        4. 保留所有合法号码
        5. 总分 > 0 时按比例归一化
        6. 全部为 0 时平均分配
        """

        if not isinstance(scores, dict):
            return {}

        clean_scores = {}

        for key, value in scores.items():

            number = self._extract_number(
                key,
                value,
            )

            if number is None:
                continue

            score = self._extract_score(
                value
            )

            if score is None:
                score = 0.0

            score = max(
                score,
                0.0,
            )

            clean_scores[number] = score

        if not clean_scores:
            return {}

        total = sum(
            clean_scores.values()
        )

        # --------------------------------------------------------
        # 所有 score = 0
        # --------------------------------------------------------

        if total <= 0:

            probability = (
                1.0
                / len(clean_scores)
            )

            return {
                number: probability
                for number in clean_scores
            }

        # --------------------------------------------------------
        # 正常归一化
        # --------------------------------------------------------

        return {
            number: score / total
            for number, score in clean_scores.items()
        }

    # ============================================================
    # Model Confidence
    # ============================================================

    def calculate_model_confidence(
        self,
        support_count,
        total_models,
    ):
        """
        计算模型支持度。

        注意：

        这不是统计学意义上的
        confidence interval。

        它表示：

            当前号码获得多少模型支持。
        """

        support_count = self._safe_float(
            support_count,
            0.0,
        )

        total_models = self._safe_float(
            total_models,
            0.0,
        )

        if (
            support_count is None
            or total_models is None
        ):
            return 0.0

        if (
            support_count <= 0
            or total_models <= 0
        ):
            return 0.0

        confidence = (
            support_count
            / total_models
        )

        confidence = min(
            max(
                confidence,
                0.0,
            ),
            1.0,
        )

        return round(
            confidence,
            6,
        )

    # ============================================================
    # Number Profiles
    # ============================================================

    def build_profiles(self, scores):
        """
        构建 Number Profile。

        输入：

            {
                8: {
                    "score": 80,
                    "support_count": 3,
                    "support_models": [
                        "hot",
                        "trend",
                        "frequency"
                    ]
                }
            }

        输出：

            [
                {
                    "number": 8,
                    "score": 80,
                    "probability": ...,
                    "model_confidence": ...,
                    "support_count": 3,
                    "support_models": [...],
                    "rank": 1
                }
            ]
        """

        if not isinstance(scores, dict):
            return []

        clean_scores = {}

        # --------------------------------------------------------
        # 清理原始数据
        # --------------------------------------------------------

        for key, item in scores.items():

            number = self._extract_number(
                key,
                item,
            )

            if number is None:
                continue

            score = self._extract_score(
                item
            )

            # ----------------------------------------------------
            # 非法 score
            # ----------------------------------------------------

            if score is None:
                score = 0.0

            # ----------------------------------------------------
            # 负分归零
            # ----------------------------------------------------

            score = max(
                score,
                0.0,
            )

            # ----------------------------------------------------
            # support count
            # ----------------------------------------------------

            support_count = 0

            if isinstance(item, dict):

                raw_count = item.get(
                    "support_count",
                    0,
                )

                try:
                    support_count = int(
                        raw_count
                    )

                except (
                    TypeError,
                    ValueError,
                ):
                    support_count = 0

            support_count = max(
                support_count,
                0,
            )

            # ----------------------------------------------------
            # support models
            # ----------------------------------------------------

            support_models = (
                self._extract_support_models(
                    item
                )
            )

            # ----------------------------------------------------
            # 如果没有显式 support_count，
            # 使用 support_models 数量作为兼容依据。
            #
            # 注意：
            # 只有 support_count == 0 时才补，
            # 不覆盖明确传入的值。
            # ----------------------------------------------------

            if (
                support_count == 0
                and support_models
            ):
                support_count = len(
                    support_models
                )

            clean_scores[number] = {

                "score": score,

                "support_count":
                    support_count,

                "support_models":
                    support_models,
            }

        if not clean_scores:
            return []

        # --------------------------------------------------------
        # 计算相对概率
        # --------------------------------------------------------

        raw_scores = {
            number: data["score"]
            for number, data
            in clean_scores.items()
        }

        probabilities = (
            self.normalize_scores(
                raw_scores
            )
        )

        # --------------------------------------------------------
        # 构建 profiles
        # --------------------------------------------------------

        profiles = []

        for number, data in (
            clean_scores.items()
        ):

            support_count = (
                data["support_count"]
            )

            support_models = (
                data["support_models"]
            )

            # ----------------------------------------------------
            # 模型支持度
            # ----------------------------------------------------

            if support_models:

                total_models = len(
                    support_models
                )

                confidence = (
                    self.calculate_model_confidence(
                        support_count,
                        total_models,
                    )
                )

            else:

                confidence = 0.0

            profile = {

                "number":
                    number,

                "score":
                    data["score"],

                "probability":
                    round(
                        probabilities.get(
                            number,
                            0.0,
                        ),
                        12,
                    ),

                "model_confidence":
                    confidence,

                "support_count":
                    support_count,

                "support_models":
                    list(
                        support_models
                    ),
            }

            profiles.append(
                profile
            )

        # --------------------------------------------------------
        # 按 score 降序
        # --------------------------------------------------------

        profiles.sort(
            key=lambda item: (
                self._safe_float(
                    item.get(
                        "score",
                        0.0,
                    ),
                    0.0,
                ),
                self._safe_float(
                    item.get(
                        "probability",
                        0.0,
                    ),
                    0.0,
                ),
            ),
            reverse=True,
        )

        # --------------------------------------------------------
        # Rank
        # --------------------------------------------------------

        for index, item in enumerate(
            profiles,
            start=1,
        ):

            item["rank"] = index

        return profiles

    # ============================================================
    # calculate
    # ============================================================

    def calculate(self, fusion_result):
        """
        Probability Engine 主入口。

        支持：

        1.

            {
                8: {...},
                26: {...}
            }

        输出：

            {
                "numbers": [...]
            }

        2.

            {
                "front": {...},
                "back": {...}
            }

        输出：

            {
                "front": [...],
                "back": [...]
            }
        """

        if not isinstance(
            fusion_result,
            dict,
        ):
            return {}

        # --------------------------------------------------------
        # front / back 分区
        # --------------------------------------------------------

        if (
            "front" in fusion_result
            or "back" in fusion_result
        ):

            result = {}

            if "front" in fusion_result:

                result["front"] = (
                    self.build_profiles(
                        fusion_result.get(
                            "front",
                            {},
                        )
                    )
                )

            if "back" in fusion_result:

                result["back"] = (
                    self.build_profiles(
                        fusion_result.get(
                            "back",
                            {},
                        )
                    )
                )

            return result

        # --------------------------------------------------------
        # flat numbers
        # --------------------------------------------------------

        return {
            "numbers": self.build_profiles(
                fusion_result
            )
        }

    # ============================================================
    # transform
    # ============================================================

    def transform(self, fusion_result):
        """
        兼容接口。
        """

        return self.calculate(
            fusion_result
        )

    # ============================================================
    # get_top_numbers
    # ============================================================

    def get_top_numbers(
        self,
        probability_result,
        count=10,
    ):
        """
        获取概率最高的 N 个号码。
        """

        try:
            count = int(count)

        except (
            TypeError,
            ValueError,
        ):
            count = 10

        count = max(
            count,
            1,
        )

        if not isinstance(
            probability_result,
            dict,
        ):
            return []

        # --------------------------------------------------------
        # 普通 numbers
        # --------------------------------------------------------

        numbers = probability_result.get(
            "numbers",
            [],
        )

        if isinstance(
            numbers,
            list,
        ):
            return numbers[:count]

        # --------------------------------------------------------
        # front
        # --------------------------------------------------------

        front = probability_result.get(
            "front",
            [],
        )

        if isinstance(
            front,
            list,
        ):
            return front[:count]

        return []

    # ============================================================
    # Compatibility API
    # ============================================================

    def model_confidence(
        self,
        support_count,
        total_models,
    ):
        """
        旧接口兼容。
        """

        return self.calculate_model_confidence(
            support_count,
            total_models,
        )

    # ============================================================
    # probability_range
    # ============================================================

    def probability_range(
        self,
        probabilities,
    ):
        """
        检查概率是否合法。

        条件：

            0 <= p <= 1

        且：

            sum(p) = 1
        """

        if not isinstance(
            probabilities,
            dict,
        ):
            return False

        values = list(
            probabilities.values()
        )

        if not values:
            return False

        clean_values = []

        for value in values:

            number = self._safe_float(
                value
            )

            if number is None:
                return False

            if (
                number < 0
                or number > 1
            ):
                return False

            clean_values.append(
                number
            )

        total = sum(
            clean_values
        )

        return abs(
            total - 1.0
        ) < 1e-6

    # ============================================================
    # profile_probability_sum
    # ============================================================

    def profile_probability_sum(
        self,
        profiles,
    ):
        """
        检查 Number Profile 中
        probability 是否总和为 1。
        """

        if not isinstance(
            profiles,
            list,
        ):
            return False

        if not profiles:
            return False

        total = 0.0

        for item in profiles:

            if not isinstance(
                item,
                dict,
            ):
                return False

            probability = self._safe_float(
                item.get(
                    "probability",
                    0.0,
                )
            )

            if probability is None:
                return False

            if (
                probability < 0
                or probability > 1
            ):
                return False

            total += probability

        return abs(
            total - 1.0
        ) < 1e-6

    # ============================================================
    # info
    # ============================================================

    def info(self):
        return {
            "version": self.VERSION,
            "name": "ProbabilityEngine",
            "role": "model relative probability engine",
        }
