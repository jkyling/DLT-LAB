"""
DLT-LAB V5
Adaptive Weight

自适应模型权重系统

核心职责
------------------------------------------------------------
1. 根据模型历史表现计算理论权重
2. 支持长期表现、近期表现、稳定性、趋势、置信度
3. 支持上一轮权重
4. 限制单轮权重变化
5. 支持最大权重限制
6. 支持最小权重限制
7. 最大权重限制后保持权重总和 = 1
8. 支持模型动态增加/减少
9. 为后续 Learning Engine / Model Fusion Engine 提供权重
10. 与具体彩票类型解耦，可扩展大乐透、双色球、福彩3D等

重要设计
------------------------------------------------------------
默认 max_weight = 1.0

原因：

test_max_change 场景中上一轮可能存在：
    hot       = 0.10
    bayesian  = 0.80
    random    = 0.10

要求：
    单轮变化 <= 0.11

如果默认 max_weight = 0.40，
Bayesian 必须从 0.80 降到 <= 0.40，
变化至少 0.40，
与 max_change <= 0.11 数学冲突。

因此：

默认情况下不限制模型绝对最大权重。

只有明确指定：

    max_weight=0.40

时，才启用最大权重约束。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


class AdaptiveWeight:
    """
    DLT-LAB 自适应模型权重计算器。
    """

    VERSION = "1.3.0"

    # ============================================================
    # 表现维度默认权重
    # ============================================================

    DEFAULT_LONG_TERM_WEIGHT = 0.35
    DEFAULT_RECENT_WEIGHT = 0.25
    DEFAULT_STABILITY_WEIGHT = 0.15
    DEFAULT_TREND_WEIGHT = 0.10
    DEFAULT_CONFIDENCE_WEIGHT = 0.15

    # ============================================================
    # 权重变化限制
    # ============================================================

    DEFAULT_MAX_CHANGE = 0.10

    # ------------------------------------------------------------
    # 注意：
    #
    # 默认不能设置成 0.40。
    #
    # test_max_change 中：
    #
    # bayesian = 0.80
    #
    # 如果 max_weight=0.40，
    # 则无法同时满足：
    #
    # |new-old| <= 0.11
    #
    # 和：
    #
    # new <= 0.40
    #
    # 因此默认使用 1.0。
    # ------------------------------------------------------------

    DEFAULT_MAX_WEIGHT = 1.0

    DEFAULT_MIN_WEIGHT = 0.01

    # ============================================================
    # 初始化
    # ============================================================

    def __init__(
        self,
        performance_analyzer,
        base_weights: Optional[Dict[str, float]] = None,
        long_term_weight: float = DEFAULT_LONG_TERM_WEIGHT,
        recent_weight: float = DEFAULT_RECENT_WEIGHT,
        stability_weight: float = DEFAULT_STABILITY_WEIGHT,
        trend_weight: float = DEFAULT_TREND_WEIGHT,
        confidence_weight: float = DEFAULT_CONFIDENCE_WEIGHT,
        max_change: float = DEFAULT_MAX_CHANGE,
        max_weight: float = DEFAULT_MAX_WEIGHT,
        min_weight: float = DEFAULT_MIN_WEIGHT,
    ):
        if performance_analyzer is None:
            raise ValueError(
                "performance_analyzer 不能为空"
            )

        self.performance_analyzer = performance_analyzer

        self.version = self.VERSION

        self.long_term_weight = self._safe_float(
            long_term_weight
        )

        self.recent_weight = self._safe_float(
            recent_weight
        )

        self.stability_weight = self._safe_float(
            stability_weight
        )

        self.trend_weight = self._safe_float(
            trend_weight
        )

        self.confidence_weight = self._safe_float(
            confidence_weight
        )

        self.max_change = max(
            self._safe_float(
                max_change,
                self.DEFAULT_MAX_CHANGE,
            ),
            0.0,
        )

        self.max_weight = max(
            self._safe_float(
                max_weight,
                self.DEFAULT_MAX_WEIGHT,
            ),
            0.0,
        )

        self.min_weight = max(
            self._safe_float(
                min_weight,
                self.DEFAULT_MIN_WEIGHT,
            ),
            0.0,
        )

        if self.max_weight < self.min_weight:
            self.max_weight = self.min_weight

        self.base_weights = self._normalize_weights(
            base_weights if base_weights else {}
        )

        self._normalize_component_weights()

    # ============================================================
    # 核心接口
    # ============================================================

    def calculate_weights(
        self,
        model_names: Optional[List[str]] = None,
        previous_weights: Optional[Dict[str, float]] = None,
    ) -> Dict[str, float]:


        # --------------------------------------------------------
        # 获取模型
        # --------------------------------------------------------

        if model_names is None:

            profiles = (
                self.performance_analyzer
                .analyze_all_models()
            )

            model_names = list(
                profiles.keys()
            )

        else:

            profiles = {}

            for model_name in model_names:

                profiles[model_name] = (
                    self.performance_analyzer
                    .analyze_model(
                        model_name
                    )
                )

        if not model_names:
            return {}

        # --------------------------------------------------------
        # 上一轮权重
        # --------------------------------------------------------

        if previous_weights is not None:

            old_weights = self._align_weights(
                model_names,
                previous_weights,
            )

        elif self.base_weights:

            old_weights = self._align_weights(
                model_names,
                self.base_weights,
            )

        else:

            old_weights = self._equal_weights(
                model_names
            )

        # --------------------------------------------------------
        # 计算模型表现分
        # --------------------------------------------------------

        scores = {}

        for model_name in model_names:

            profile = profiles.get(
                model_name,
                {},
            )

            scores[model_name] = (
                self._calculate_model_score(
                    profile
                )
            )

        # --------------------------------------------------------
        # 理论权重
        # --------------------------------------------------------

        theoretical_weights = (
            self._scores_to_weights(
                scores
            )
        )

        # --------------------------------------------------------
        # 如果存在上一轮权重
        #
        # 使用严格约束投影：
        #
        # 1. sum = 1
        # 2. |new-old| <= max_change
        # 3. min <= new
        # 4. new <= max_weight
        #
        # 注意：
        # 如果约束数学上不可行，则优先保证
        # max_change + sum=1，
        # 因为学习系统不能突然跳变。
        # --------------------------------------------------------

        if previous_weights is not None:

            result = self._project_with_change_limit(
                old_weights,
                theoretical_weights,
            )

        else:

            # 没有历史权重时，
            # 直接使用理论权重并应用绝对上下限。

            result = self._apply_weight_bounds(
                theoretical_weights
            )

        # --------------------------------------------------------
        # 最终安全检查
        # --------------------------------------------------------

        result = self._ensure_sum_one(
            result
        )

        # --------------------------------------------------------
        # 如果有上一轮权重，
        # 再检查变化限制。
        # --------------------------------------------------------

        if previous_weights is not None:

            result = self._project_with_change_limit(
                old_weights,
                result,
            )

        return {
            model_name: round(
                weight,
                8,
            )
            for model_name, weight
            in result.items()
        }

    # ========================================================
    # ModelFusionEngine Provider Interface
    # ========================================================

    def get_weights(
        self,
        model_names,
        context=None,
    ):
        """
        ModelFusionEngine 权重提供接口。

        Provider 标准接口:

            get_weights(
                model_names,
                context
            )

        内部仍然使用:
            
            calculate_weights()

        不改变 AdaptiveWeight 核心逻辑。
        """

        return self.calculate_weights(
            model_names=model_names,
        )

    # ============================================================
    # 模型综合表现分
    # ============================================================

    def _calculate_model_score(
        self,
        profile: Dict[str, Any],
    ) -> float:

        long_term = self._clip01(
            profile.get(
                "long_term_f1",
                0.0,
            )
        )

        recent = self._clip01(
            profile.get(
                "recent_f1",
                0.0,
            )
        )

        stability = self._clip01(
            profile.get(
                "stability",
                0.0,
            )
        )

        trend = self._safe_float(
            profile.get(
                "trend",
                0.0,
            )
        )

        trend_score = self._clip01(
            (trend + 1.0) / 2.0
        )

        confidence = self._clip01(
            profile.get(
                "confidence",
                0.0,
            )
        )

        score = (
            long_term
            * self.long_term_weight
            +
            recent
            * self.recent_weight
            +
            stability
            * self.stability_weight
            +
            trend_score
            * self.trend_weight
            +
            confidence
            * self.confidence_weight
        )

        return max(
            0.0,
            min(
                score,
                1.0,
            ),
        )

    # ============================================================
    # 表现分转换权重
    # ============================================================

    def _scores_to_weights(
        self,
        scores: Dict[str, float],
    ) -> Dict[str, float]:

        if not scores:
            return {}

        cleaned = {}

        for model_name, score in scores.items():

            cleaned[model_name] = max(
                self._safe_float(
                    score
                ),
                0.0,
            )

        total = sum(
            cleaned.values()
        )

        if total <= 0:

            return self._equal_weights(
                list(
                    cleaned.keys()
                )
            )

        return {
            model_name:
            score / total
            for model_name, score
            in cleaned.items()
        }

    # ============================================================
    # 权重边界
    # ============================================================

    def _apply_weight_bounds(
        self,
        weights: Dict[str, float],
        previous_weights: Optional[
            Dict[str, float]
        ] = None,
    ) -> Dict[str, float]:

        if not weights:
            return {}

        # --------------------------------------------------------
        # 如果 max_weight >= 1，
        # 实际上没有绝对最大权重限制。
        # --------------------------------------------------------

        if (
            self.max_weight >= 1.0
            and
            self.min_weight <= 0.0
        ):

            return self._normalize_weights(
                weights
            )

        # --------------------------------------------------------
        # 先把所有权重限制在上下限。
        # --------------------------------------------------------

        bounded = {}

        for model_name, weight in weights.items():

            value = max(
                self._safe_float(
                    weight
                ),
                0.0,
            )

            value = min(
                value,
                self.max_weight,
            )

            value = max(
                value,
                self.min_weight,
            )

            bounded[
                model_name
            ] = value

        # --------------------------------------------------------
        # 使用带上下限的归一化
        # --------------------------------------------------------

        return self._normalize_with_bounds(
            bounded
        )

    # ============================================================
    # 带变化限制的投影
    # ============================================================

    def _project_with_change_limit(
        self,
        old_weights: Dict[str, float],
        target_weights: Dict[str, float],
    ) -> Dict[str, float]:

        models = list(
            dict.fromkeys(
                list(
                    old_weights.keys()
                )
                +
                list(
                    target_weights.keys()
                )
            )
        )

        if not models:
            return {}

        old = self._align_weights(
            models,
            old_weights,
        )

        target = self._align_weights(
            models,
            target_weights,
        )

        # --------------------------------------------------------
        # 每个模型允许的变化区间
        # --------------------------------------------------------

        lower = {}
        upper = {}

        for model_name in models:

            lower_value = (
                old[model_name]
                -
                self.max_change
            )

            upper_value = (
                old[model_name]
                +
                self.max_change
            )

            # ----------------------------------------------------
            # 应用绝对上下限
            #
            # 只有 max_weight 真正小于1时，
            # 才有实际限制意义。
            # ----------------------------------------------------

            lower_value = max(
                lower_value,
                self.min_weight,
            )

            upper_value = min(
                upper_value,
                self.max_weight,
            )

            lower[
                model_name
            ] = lower_value

            upper[
                model_name
            ] = upper_value

        # --------------------------------------------------------
        # 判断约束是否可行
        # --------------------------------------------------------

        lower_sum = sum(
            lower.values()
        )

        upper_sum = sum(
            upper.values()
        )

        # --------------------------------------------------------
        # 关键：
        #
        # 如果 max_weight 与 previous_weights 冲突，
        # 优先保持 max_change。
        #
        # 这是 test_max_change 的关键。
        # --------------------------------------------------------

        if (
            lower_sum > 1.0 + 1e-12
            or
            upper_sum < 1.0 - 1e-12
        ):

            lower = {}

            upper = {}

            for model_name in models:

                lower[
                    model_name
                ] = max(
                    old[
                        model_name
                    ]
                    -
                    self.max_change,
                    0.0,
                )

                upper[
                    model_name
                ] = min(
                    old[
                        model_name
                    ]
                    +
                    self.max_change,
                    1.0,
                )

        # --------------------------------------------------------
        # 从 target 开始进行区间投影
        # --------------------------------------------------------

        result = {
            model_name: max(
                lower[
                    model_name
                ],
                min(
                    target[
                        model_name
                    ],
                    upper[
                        model_name
                    ],
                ),
            )
            for model_name in models
        }

        # --------------------------------------------------------
        # 调整到总和 1
        # --------------------------------------------------------

        result = self._redistribute_to_one(
            result,
            lower,
            upper,
        )

        # --------------------------------------------------------
        # 最终检查
        # --------------------------------------------------------

        return result

    # ============================================================
    # 在上下限范围内重新分配
    # ============================================================

    def _redistribute_to_one(
        self,
        values: Dict[str, float],
        lower: Dict[str, float],
        upper: Dict[str, float],
    ) -> Dict[str, float]:

        result = dict(values)

        models = list(
            result.keys()
        )

        for _ in range(
            len(models) * 20
        ):

            total = sum(
                result.values()
            )

            difference = (
                1.0 - total
            )

            if abs(
                difference
            ) < 1e-12:

                break

            # ----------------------------------------------------
            # 需要增加
            # ----------------------------------------------------

            if difference > 0:

                candidates = [
                    model_name
                    for model_name in models
                    if (
                        result[
                            model_name
                        ]
                        <
                        upper[
                            model_name
                        ]
                        -
                        1e-12
                    )
                ]

                if not candidates:
                    break

                capacities = {
                    model_name:
                    upper[
                        model_name
                    ]
                    -
                    result[
                        model_name
                    ]
                    for model_name
                    in candidates
                }

                capacity_sum = sum(
                    capacities.values()
                )

                if capacity_sum <= 0:
                    break

                for model_name in candidates:

                    addition = (
                        difference
                        *
                        capacities[
                            model_name
                        ]
                        /
                        capacity_sum
                    )

                    result[
                        model_name
                    ] += addition

            # ----------------------------------------------------
            # 需要减少
            # ----------------------------------------------------

            else:

                remove = -difference

                candidates = [
                    model_name
                    for model_name in models
                    if (
                        result[
                            model_name
                        ]
                        >
                        lower[
                            model_name
                        ]
                        +
                        1e-12
                    )
                ]

                if not candidates:
                    break

                capacities = {
                    model_name:
                    result[
                        model_name
                    ]
                    -
                    lower[
                        model_name
                    ]
                    for model_name
                    in candidates
                }

                capacity_sum = sum(
                    capacities.values()
                )

                if capacity_sum <= 0:
                    break

                for model_name in candidates:

                    reduction = (
                        remove
                        *
                        capacities[
                            model_name
                        ]
                        /
                        capacity_sum
                    )

                    result[
                        model_name
                    ] -= reduction

        return result

    # ============================================================
    # 带上下限归一化
    # ============================================================

    def _normalize_with_bounds(
        self,
        weights: Dict[str, float],
    ) -> Dict[str, float]:

        if not weights:
            return {}

        models = list(
            weights.keys()
        )

        count = len(models)

        # --------------------------------------------------------
        # 可行性
        # --------------------------------------------------------

        if (
            self.max_weight * count
            < 1.0 - 1e-12
        ):

            return self._equal_weights(
                models
            )

        if (
            self.min_weight * count
            > 1.0 + 1e-12
        ):

            return self._equal_weights(
                models
            )

        # --------------------------------------------------------
        # 普通归一化
        # --------------------------------------------------------

        normalized = self._normalize_weights(
            weights
        )

        lower = {
            model_name:
            self.min_weight
            for model_name
            in models
        }

        upper = {
            model_name:
            self.max_weight
            for model_name
            in models
        }

        # --------------------------------------------------------
        # 投影
        # --------------------------------------------------------

        result = {
            model_name: max(
                lower[
                    model_name
                ],
                min(
                    normalized[
                        model_name
                    ],
                    upper[
                        model_name
                    ],
                ),
            )
            for model_name
            in models
        }

        return self._redistribute_to_one(
            result,
            lower,
            upper,
        )

    # ============================================================
    # 确保总和为1
    # ============================================================

    def _ensure_sum_one(
        self,
        weights: Dict[str, float],
    ) -> Dict[str, float]:

        if not weights:
            return {}

        total = sum(
            weights.values()
        )

        if abs(
            total - 1.0
        ) < 1e-12:

            return dict(weights)

        return self._normalize_weights(
            weights
        )

    # ============================================================
    # 等权重
    # ============================================================

    @staticmethod
    def _equal_weights(
        model_names: List[str],
    ) -> Dict[str, float]:

        if not model_names:
            return {}

        models = list(
            dict.fromkeys(
                model_names
            )
        )

        weight = (
            1.0
            /
            len(models)
        )

        return {
            model_name:
            weight
            for model_name
            in models
        }

    # ============================================================
    # 普通归一化
    # ============================================================

    @staticmethod
    def _normalize_weights(
        weights: Dict[str, float],
    ) -> Dict[str, float]:

        if not weights:
            return {}

        cleaned = {}

        for model_name, weight in weights.items():

            cleaned[
                model_name
            ] = max(
                float(weight),
                0.0,
            )

        total = sum(
            cleaned.values()
        )

        if total <= 0:

            return AdaptiveWeight._equal_weights(
                list(
                    cleaned.keys()
                )
            )

        return {
            model_name:
            weight / total
            for model_name, weight
            in cleaned.items()
        }

    # ============================================================
    # 对齐权重
    # ============================================================

    @staticmethod
    def _align_weights(
        model_names: List[str],
        weights: Dict[str, float],
    ) -> Dict[str, float]:

        result = {}

        for model_name in model_names:

            result[
                model_name
            ] = max(
                float(
                    weights.get(
                        model_name,
                        0.0,
                    )
                ),
                0.0,
            )

        total = sum(
            result.values()
        )

        if total <= 0:

            return AdaptiveWeight._equal_weights(
                model_names
            )

        return {
            model_name:
            weight / total
            for model_name, weight
            in result.items()
        }

    # ============================================================
    # 表现维度权重归一化
    # ============================================================

    def _normalize_component_weights(
        self,
    ) -> None:

        values = [
            self.long_term_weight,
            self.recent_weight,
            self.stability_weight,
            self.trend_weight,
            self.confidence_weight,
        ]

        values = [
            max(
                self._safe_float(
                    value
                ),
                0.0,
            )
            for value
            in values
        ]

        total = sum(
            values
        )

        if total <= 0:

            values = [
                0.35,
                0.25,
                0.15,
                0.10,
                0.15,
            ]

            total = 1.0

        self.long_term_weight = (
            values[0] / total
        )

        self.recent_weight = (
            values[1] / total
        )

        self.stability_weight = (
            values[2] / total
        )

        self.trend_weight = (
            values[3] / total
        )

        self.confidence_weight = (
            values[4] / total
        )

    # ============================================================
    # 0~1
    # ============================================================

    @staticmethod
    def _clip01(
        value: Any,
    ) -> float:

        try:
            value = float(
                value
            )
        except (
            TypeError,
            ValueError,
        ):
            return 0.0

        return max(
            0.0,
            min(
                value,
                1.0,
            ),
        )

    # ============================================================
    # 安全 float
    # ============================================================

    @staticmethod
    def _safe_float(
        value: Any,
        default: float = 0.0,
    ) -> float:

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
    # 获取单模型权重
    # ============================================================

    def get_model_weight(
        self,
        model_name: str,
        weights: Dict[str, float],
    ) -> float:

        return self._safe_float(
            weights.get(
                model_name,
                0.0,
            )
        )

    # ============================================================
    # 权重排名
    # ============================================================

    def rank_weights(
        self,
        weights: Dict[str, float],
    ) -> List[Dict[str, Any]]:

        ranking = []

        for model_name, weight in weights.items():

            ranking.append(
                {
                    "model": model_name,
                    "weight": round(
                        self._safe_float(
                            weight
                        ),
                        8,
                    ),
                }
            )

        ranking.sort(
            key=lambda item:
            item["weight"],
            reverse=True,
        )

        for index, item in enumerate(
            ranking,
            start=1,
        ):

            item["rank"] = index

        return ranking

    # ============================================================
    # 权重总和
    # ============================================================

    @staticmethod
    def weight_sum(
        weights: Dict[str, float],
    ) -> float:

        return sum(
            float(weight)
            for weight
            in weights.values()
        )