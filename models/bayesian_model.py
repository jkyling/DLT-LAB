"""
DLT-LAB V5.2
Bayesian Model

贝叶斯概率评分模型

兼容：
1. 旧版 Feature 结构：
   {
       number: {
           "frequency": value
       }
   }

2. V5 FeaturePipeline 新结构：
   {
       number: value
   }

3. hot_score：
   - 旧版测试可能使用 90 / 80 / 70
   - 新版 FeaturePipeline 使用 0~1

4. trend_score：
   - 0~1
"""

from typing import Any, Dict


class BayesianModel:

    VERSION = "1.0.0"

    def __init__(self, weight=1.0):

        self.weight = weight

    # =========================================================
    # 通用数值读取
    # =========================================================

    @staticmethod
    def _extract_value(
        data: Any,
        key: str,
        default: float = 0.0,
    ) -> float:
        """
        兼容：

        data = {
            "frequency": 70
        }

        或：

        data = 70
        """

        if isinstance(data, dict):

            value = data.get(
                key,
                default
            )

        else:

            value = data

        try:

            return float(value)

        except (
            TypeError,
            ValueError,
        ):

            return float(default)

    # =========================================================
    # 归一化
    # =========================================================

    @staticmethod
    def normalize(
        value,
        max_value,
    ):

        try:

            value = float(value)
            max_value = float(max_value)

        except (
            TypeError,
            ValueError,
        ):

            return 0.0

        if max_value <= 0:

            return 0.0

        return value / max_value

    # =========================================================
    # 热度归一化
    # =========================================================

    @staticmethod
    def _normalize_hot(
        value: float,
    ) -> float:
        """
        兼容两种格式：

        0~1：
            0.783

        0~100：
            78.3
        """

        try:

            value = float(value)

        except (
            TypeError,
            ValueError,
        ):

            return 0.0

        if value > 1:

            value = value / 100.0

        return max(
            0.0,
            min(
                value,
                1.0
            )
        )

    # =========================================================
    # 趋势归一化
    # =========================================================

    @staticmethod
    def _normalize_trend(
        value: float,
    ) -> float:
        """
        当前趋势模型使用 0~1。

        同时兼容旧数据可能出现的 0~100。
        """

        try:

            value = float(value)

        except (
            TypeError,
            ValueError,
        ):

            return 0.0

        if value > 1:

            value = value / 100.0

        return max(
            0.0,
            min(
                value,
                1.0
            )
        )

    # =========================================================
    # Bayesian Prediction
    # =========================================================

    def predict(
        self,
        frequency_feature,
        hot_feature,
        trend_feature,
    ):

        scores: Dict[int, float] = {}

        # -----------------------------------------------------
        # 防御性处理
        # -----------------------------------------------------

        if not isinstance(
            frequency_feature,
            dict,
        ):

            return scores

        if not isinstance(
            hot_feature,
            dict,
        ):

            hot_feature = {}

        if not isinstance(
            trend_feature,
            dict,
        ):

            trend_feature = {}

        # -----------------------------------------------------
        # 获取频率
        # -----------------------------------------------------

        frequency_values = []

        for data in frequency_feature.values():

            frequency = self._extract_value(
                data,
                "frequency",
                0,
            )

            frequency_values.append(
                frequency
            )

        if not frequency_values:

            return scores

        max_frequency = max(
            frequency_values
        )

        # -----------------------------------------------------
        # 逐号码计算
        # -----------------------------------------------------

        for num, data in frequency_feature.items():

            # ================================================
            # 1. Frequency / Prior
            # ================================================

            frequency = self._extract_value(
                data,
                "frequency",
                0,
            )

            prior = self.normalize(
                frequency,
                max_frequency,
            )

            # ================================================
            # 2. Hot
            # ================================================

            hot_data = hot_feature.get(
                num,
                0,
            )

            hot_value = self._extract_value(
                hot_data,
                "hot_score",
                0,
            )

            hot = self._normalize_hot(
                hot_value
            )

            # ================================================
            # 3. Trend
            # ================================================

            trend_data = trend_feature.get(
                num,
                0,
            )

            trend_value = self._extract_value(
                trend_data,
                "trend_score",
                0,
            )

            trend = self._normalize_trend(
                trend_value
            )

            # ================================================
            # 4. Bayesian Composite Score
            # ================================================

            posterior = (

                prior * 50

                +

                hot * 30

                +

                trend * 20

            )

            scores[num] = round(
                posterior * self.weight,
                2,
            )

        return scores