"""
DLT-LAB V5.0
Adaptive Weight Provider
============================================================

统一模型权重提供接口。

职责：

1. 静态模型权重
2. Adaptive Weight 动态权重
3. 外部 weight_getter
4. 权重归一化
5. 最小权重限制
6. 最大权重限制
7. 缺失模型处理
8. Equal Weight fallback
9. Callable 接口
10. 为 Model Fusion Engine 提供统一权重入口


权重来源优先级：

    weight_getter
          ↓
    adaptive_weight
          ↓
    static weights
          ↓
    equal fallback


最终处理：

    原始权重
       ↓
    清洗
       ↓
    归一化
       ↓
    min/max 约束
       ↓
    受约束重新分配
       ↓
    最终归一化结果


注意：

本模块只负责“提供权重”。

不负责：

    - 模型预测
    - 模型训练
    - 模型评分
    - Feature Pipeline
    - Recommendation Engine
"""

from __future__ import annotations

from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    Optional,
)


# ============================================================
# Exception
# ============================================================


class AdaptiveWeightProviderError(Exception):
    """
    Adaptive Weight Provider 专用异常。
    """

    pass


# ============================================================
# Provider
# ============================================================


class AdaptiveWeightProvider:
    """
    DLT-LAB Adaptive Weight Provider。

    支持：

        1. 静态 weights
        2. adaptive_weight
        3. weight_getter
        4. fallback_equal
        5. normalize
        6. min_weight
        7. max_weight

    示例：

        provider = AdaptiveWeightProvider(
            weights={
                "hot_cold": 5,
                "omission": 3,
                "frequency": 2,
            }
        )

        result = provider.get_weights(
            [
                "hot_cold",
                "omission",
                "frequency",
            ]
        )

    返回：

        {
            "hot_cold": 0.5,
            "omission": 0.3,
            "frequency": 0.2,
        }
    """

    VERSION = "1.1.0"

    # ========================================================
    # 初始化
    # ========================================================

    def __init__(
        self,
        adaptive_weight=None,
        weights: Optional[
            Dict[str, float]
        ] = None,
        *,
        fallback_equal: bool = True,
        normalize: bool = True,
        min_weight: float = 0.0,
        max_weight: float = 1.0,
        weight_getter: Optional[
            Callable
        ] = None,
    ):
        """
        初始化 Provider。

        Parameters
        ----------
        adaptive_weight:
            AdaptiveWeight 实例。

        weights:
            静态模型权重。

        fallback_equal:
            无有效权重时是否使用等权。

        normalize:
            是否最终归一化到总和 1。

        min_weight:
            最低权重。

        max_weight:
            最高权重。

        weight_getter:
            外部动态权重函数。
        """

        self.adaptive_weight = (
            adaptive_weight
        )

        self.weights = dict(
            weights or {}
        )

        self.fallback_equal = bool(
            fallback_equal
        )

        self.normalize = bool(
            normalize
        )

        self.min_weight = float(
            min_weight
        )

        self.max_weight = float(
            max_weight
        )

        self.weight_getter = (
            weight_getter
        )

        self._validate_config()

    # ========================================================
    # Callable
    # ========================================================

    def __call__(
        self,
        model_names,
        context=None,
    ) -> Dict[str, float]:
        """
        Provider Callable 接口。

        支持：

            provider(
                ["hot_cold", "omission"],
                context,
            )
        """

        return self.get_weights(
            model_names,
            context=context,
        )

    # ========================================================
    # 主接口
    # ========================================================

    def get_weights(
        self,
        model_names: Iterable[str],
        context: Optional[
            Dict[str, Any]
        ] = None,
    ) -> Dict[str, float]:
        """
        获取最终模型权重。

        优先级：

            1. weight_getter
            2. adaptive_weight
            3. static weights
            4. equal fallback
        """

        names = (
            self._normalize_model_names(
                model_names
            )
        )

        if not names:
            return {}

        context = dict(
            context or {}
        )

        # ----------------------------------------------------
        # 1. 外部 weight_getter
        # ----------------------------------------------------

        if self.weight_getter is not None:

            result = (
                self._call_weight_getter(
                    names,
                    context,
                )
            )

            if result:

                return self._finalize(
                    names,
                    result,
                )

        # ----------------------------------------------------
        # 2. Adaptive Weight
        # ----------------------------------------------------

        if self.adaptive_weight is not None:

            result = (
                self._get_adaptive_weights(
                    names,
                    context,
                )
            )

            if result:

                return self._finalize(
                    names,
                    result,
                )

        # ----------------------------------------------------
        # 3. 静态权重
        # ----------------------------------------------------

        if self.weights:

            return self._finalize(
                names,
                self.weights,
            )

        # ----------------------------------------------------
        # 4. Equal fallback
        # ----------------------------------------------------

        if self.fallback_equal:

            return self._equal_weights(
                names
            )

        raise AdaptiveWeightProviderError(
            "没有可用的模型权重"
        )

    # ========================================================
    # weight_getter
    # ========================================================

    def _call_weight_getter(
        self,
        model_names,
        context=None,
    ) -> Dict[str, float]:
        """
        调用外部 weight_getter。

        支持以下形式：

            getter(models, context)

            getter(
                models,
                context=context
            )

            getter(models)

            getter(
                context=context
            )

            getter()
        """

        getter = (
            self.weight_getter
        )

        if getter is None:
            return {}

        context = dict(
            context or {}
        )

        attempts = (
            lambda: getter(
                model_names,
                context,
            ),

            lambda: getter(
                model_names,
                context=context,
            ),

            lambda: getter(
                model_names,
            ),

            lambda: getter(
                context=context,
            ),

            lambda: getter(),
        )

        last_type_error = None

        for attempt in attempts:

            try:

                result = attempt()

                return (
                    self._extract_weights(
                        result
                    )
                )

            except TypeError as exc:

                last_type_error = exc

        if last_type_error is not None:

            raise last_type_error

        return {}

    # ========================================================
    # Adaptive Weight
    # ========================================================

    def _get_adaptive_weights(
        self,
        model_names,
        context=None,
    ) -> Dict[str, float]:
        """
        从 AdaptiveWeight 获取权重。

        支持：

            get_weights()
            get_current_weights()
            calculate_weights()

        以及：

            weights
            model_weights
            adaptive_weights
            current_weights
            weight_map
        """

        adaptive = (
            self.adaptive_weight
        )

        if adaptive is None:
            return {}

        context = dict(
            context or {}
        )

        # ----------------------------------------------------
        # 方法接口
        # ----------------------------------------------------

        method_names = (
            "get_weights",
            "get_current_weights",
            "calculate_weights",
        )

        for method_name in method_names:

            method = getattr(
                adaptive,
                method_name,
                None,
            )

            if not callable(
                method
            ):
                continue

            result = (
                self._call_compatible(
                    method,
                    model_names,
                    context,
                )
            )

            result = (
                self._extract_weights(
                    result
                )
            )

            if result:
                return result

        # ----------------------------------------------------
        # 属性接口
        # ----------------------------------------------------

        attribute_names = (
            "weights",
            "model_weights",
            "adaptive_weights",
            "current_weights",
            "weight_map",
        )

        for attr_name in attribute_names:

            value = getattr(
                adaptive,
                attr_name,
                None,
            )

            if isinstance(
                value,
                dict,
            ):

                return dict(
                    value
                )

        return {}

    # ========================================================
    # Adaptive 方法兼容调用
    # ========================================================

    def _call_compatible(
        self,
        method,
        model_names,
        context=None,
    ):
        """
        兼容 AdaptiveWeight 方法签名。

        支持：

            method(
                model_names,
                context,
            )

            method(
                model_names,
                context=context,
            )

            method(
                model_names,
            )

            method(
                context=context,
            )

            method()
        """

        context = dict(
            context or {}
        )

        attempts = (
            lambda: method(
                model_names,
                context,
            ),

            lambda: method(
                model_names,
                context=context,
            ),

            lambda: method(
                model_names,
            ),

            lambda: method(
                context=context,
            ),

            lambda: method(),
        )

        last_type_error = None

        for attempt in attempts:

            try:

                return attempt()

            except TypeError as exc:

                last_type_error = exc

        if last_type_error is not None:

            raise last_type_error

        return None

    # ========================================================
    # 提取权重
    # ========================================================

    @staticmethod
    def _extract_weights(
        result,
    ) -> Dict[str, float]:
        """
        从不同返回结构中提取权重。

        形式一：

            {
                "hot_cold": 0.5,
                "omission": 0.3,
            }

        形式二：

            {
                "weights": {
                    "hot_cold": 0.5,
                    "omission": 0.3,
                }
            }
        """

        if result is None:
            return {}

        if isinstance(
            result,
            dict,
        ):

            if "weights" in result:

                nested = result.get(
                    "weights"
                )

                if isinstance(
                    nested,
                    dict,
                ):

                    return dict(
                        nested
                    )

                return {}

            return dict(
                result
            )

        return {}

    # ========================================================
    # 最终处理
    # ========================================================

    def _finalize(
        self,
        model_names,
        weights,
    ) -> Dict[str, float]:
        """
        最终权重处理。

        处理：

            1. 清洗
            2. 缺失模型补 0
            3. 初始归一化
            4. min_weight
            5. max_weight
            6. 受约束重新分配
            7. 最终总和检查
        """

        names = list(
            model_names
        )

        if not names:
            return {}

        # ----------------------------------------------------
        # 1. 清洗原始权重
        # ----------------------------------------------------

        raw = {}

        for name in names:

            value = weights.get(
                name,
                0.0,
            )

            try:

                value = float(
                    value
                )

            except (
                TypeError,
                ValueError,
            ):

                raise AdaptiveWeightProviderError(
                    f"模型权重无效: {name}"
                )

            if value < 0:

                raise AdaptiveWeightProviderError(
                    f"模型权重不能为负数: {name}"
                )

            raw[name] = value

        # ----------------------------------------------------
        # 2. 原始权重总和
        # ----------------------------------------------------

        raw_total = sum(
            raw.values()
        )

        if raw_total <= 0:

            if self.fallback_equal:

                return (
                    self._equal_weights(
                        names
                    )
                )

            raise AdaptiveWeightProviderError(
                "所有模型权重均为0"
            )

        # ----------------------------------------------------
        # 3. normalize=False
        # ----------------------------------------------------

        if not self.normalize:

            result = {}

            for name in names:

                value = raw[name]

                if value < self.min_weight:

                    value = (
                        self.min_weight
                    )

                if value > self.max_weight:

                    value = (
                        self.max_weight
                    )

                result[name] = value

            return result

        # ----------------------------------------------------
        # 4. 初始归一化
        # ----------------------------------------------------

        normalized = {
            name:
                raw[name] / raw_total
            for name in names
        }

        # ----------------------------------------------------
        # 5. 检查 min/max 是否有数学可行解
        # ----------------------------------------------------

        count = len(
            names
        )

        if (
            self.min_weight
            * count
            > 1.0 + 1e-12
        ):

            raise AdaptiveWeightProviderError(
                "min_weight过大，无法满足总和为1"
            )

        if (
            self.max_weight
            * count
            < 1.0 - 1e-12
        ):

            raise AdaptiveWeightProviderError(
                "max_weight过小，无法满足总和为1"
            )

        # ----------------------------------------------------
        # 6. 没有边界限制
        # ----------------------------------------------------

        if (
            self.min_weight <= 0.0
            and self.max_weight >= 1.0
        ):

            return normalized

        # ----------------------------------------------------
        # 7. Active Set / Water Filling
        # ----------------------------------------------------

        result = dict(
            normalized
        )

        free = set(
            names
        )

        fixed = {}

        remaining_total = 1.0

        # 最大迭代次数：
        # 正常情况下每轮至少锁定一个模型。
        max_iterations = (
            count * 4 + 10
        )

        for _ in range(
            max_iterations
        ):

            if not free:
                break

            # ------------------------------------------------
            # 当前自由模型的原始比例
            # ------------------------------------------------

            free_raw_total = sum(
                normalized[name]
                for name in free
            )

            if free_raw_total <= 0:

                equal_value = (
                    remaining_total
                    / len(free)
                )

                for name in free:

                    fixed[name] = (
                        equal_value
                    )

                free.clear()

                break

            # ------------------------------------------------
            # 根据剩余总量重新计算
            # ------------------------------------------------

            proposed = {}

            for name in free:

                proposed[name] = (
                    remaining_total
                    *
                    normalized[name]
                    /
                    free_raw_total
                )

            changed = False

            # ------------------------------------------------
            # 先处理最小权重
            # ------------------------------------------------

            for name in list(
                free
            ):

                value = (
                    proposed[name]
                )

                if (
                    value
                    < self.min_weight
                    - 1e-12
                ):

                    fixed[name] = (
                        self.min_weight
                    )

                    remaining_total -= (
                        self.min_weight
                    )

                    free.remove(
                        name
                    )

                    changed = True

            # ------------------------------------------------
            # 检查剩余量
            # ------------------------------------------------

            if (
                remaining_total
                < -1e-12
            ):

                raise AdaptiveWeightProviderError(
                    "最低权重约束无法满足"
                )

            if not free:

                break

            # ------------------------------------------------
            # 重新计算最大权重
            #
            # 注意：
            # min 锁定后必须重新计算，
            # 不能使用上一轮 proposed。
            # ------------------------------------------------

            free_raw_total = sum(
                normalized[name]
                for name in free
            )

            if free_raw_total <= 0:

                equal_value = (
                    remaining_total
                    / len(free)
                )

                for name in free:

                    fixed[name] = (
                        equal_value
                    )

                free.clear()

                break

            proposed = {}

            for name in free:

                proposed[name] = (
                    remaining_total
                    *
                    normalized[name]
                    /
                    free_raw_total
                )

            # ------------------------------------------------
            # 处理最大权重
            # ------------------------------------------------

            for name in list(
                free
            ):

                value = (
                    proposed[name]
                )

                if (
                    value
                    > self.max_weight
                    + 1e-12
                ):

                    fixed[name] = (
                        self.max_weight
                    )

                    remaining_total -= (
                        self.max_weight
                    )

                    free.remove(
                        name
                    )

                    changed = True

            # ------------------------------------------------
            # 如果没有任何模型被锁定，
            # 当前分配已经满足全部边界。
            # ------------------------------------------------

            if not changed:

                for name in free:

                    fixed[name] = (
                        proposed[name]
                    )

                free.clear()

                break

            # ------------------------------------------------
            # 剩余权重不能为负
            # ------------------------------------------------

            if (
                remaining_total
                < -1e-12
            ):

                raise AdaptiveWeightProviderError(
                    "最大/最小权重约束无法满足"
                )

            if (
                abs(
                    remaining_total
                )
                <= 1e-12
            ):

                for name in free:

                    fixed[name] = 0.0

                free.clear()

                break

        # ----------------------------------------------------
        # 8. 组合最终结果
        # ----------------------------------------------------

        result = {}

        for name in names:

            result[name] = float(
                fixed.get(
                    name,
                    0.0,
                )
            )

        # ----------------------------------------------------
        # 9. 最终边界检查
        # ----------------------------------------------------

        for name in names:

            value = result[name]

            if (
                value
                < self.min_weight
                - 1e-9
            ):

                raise AdaptiveWeightProviderError(
                    f"模型{name}低于最低权重限制"
                )

            if (
                value
                > self.max_weight
                + 1e-9
            ):

                raise AdaptiveWeightProviderError(
                    f"模型{name}超过最高权重限制"
                )

        # ----------------------------------------------------
        # 10. 最终总和
        # ----------------------------------------------------

        final_total = sum(
            result.values()
        )

        if abs(
            final_total - 1.0
        ) > 1e-8:

            raise AdaptiveWeightProviderError(
                "最终权重没有正确归一化"
                f": total={final_total}"
            )

        return result

    # ========================================================
    # Equal Weight
    # ========================================================

    @staticmethod
    def _equal_weights(
        model_names,
    ) -> Dict[str, float]:
        """
        等权 fallback。
        """

        names = list(
            model_names
        )

        if not names:
            return {}

        value = (
            1.0
            /
            len(names)
        )

        return {
            name: value
            for name in names
        }

    # ========================================================
    # 模型名称标准化
    # ========================================================

    @staticmethod
    def _normalize_model_names(
        model_names,
    ):
        """
        模型名称标准化。

        功能：

            None      → 忽略
            空字符串   → 忽略
            重复模型   → 去重
        """

        if model_names is None:
            return []

        result = []

        for name in model_names:

            if name is None:
                continue

            name = str(
                name
            ).strip()

            if not name:
                continue

            if name not in result:

                result.append(
                    name
                )

        return result

    # ========================================================
    # 配置验证
    # ========================================================

    def _validate_config(
        self,
    ):
        """
        Provider 配置验证。
        """

        if (
            self.min_weight
            < 0
        ):

            raise AdaptiveWeightProviderError(
                "min_weight不能小于0"
            )

        if (
            self.max_weight
            < 0
        ):

            raise AdaptiveWeightProviderError(
                "max_weight不能小于0"
            )

        if (
            self.min_weight
            > self.max_weight
        ):

            raise AdaptiveWeightProviderError(
                "min_weight不能大于max_weight"
            )

        if (
            self.min_weight
            > 1.0
        ):

            raise AdaptiveWeightProviderError(
                "min_weight不能大于1"
            )

        if (
            self.max_weight
            > 1.0
        ):

            raise AdaptiveWeightProviderError(
                "max_weight不能大于1"
            )

    # ========================================================
    # 设置静态权重
    # ========================================================

    def set_weights(
        self,
        weights: Dict[str, float],
    ):
        """
        设置静态模型权重。
        """

        if not isinstance(
            weights,
            dict,
        ):

            raise AdaptiveWeightProviderError(
                "weights必须是dict"
            )

        self.weights = dict(
            weights
        )

    # ========================================================
    # 获取静态权重
    # ========================================================

    def get_static_weights(
        self,
    ) -> Dict[str, float]:
        """
        获取原始静态权重。
        """

        return dict(
            self.weights
        )

    # ========================================================
    # 清空静态权重
    # ========================================================

    def clear_static_weights(
        self,
    ):
        """
        清空静态权重。
        """

        self.weights = {}

    # ========================================================
    # 设置 Adaptive Weight
    # ========================================================

    def set_adaptive_weight(
        self,
        adaptive_weight,
    ):
        """
        设置 AdaptiveWeight 实例。
        """

        self.adaptive_weight = (
            adaptive_weight
        )

    # ========================================================
    # 设置 weight_getter
    # ========================================================

    def set_weight_getter(
        self,
        weight_getter,
    ):
        """
        设置外部动态权重函数。
        """

        if (
            weight_getter is not None
            and not callable(
                weight_getter
            )
        ):

            raise AdaptiveWeightProviderError(
                "weight_getter必须是callable"
            )

        self.weight_getter = (
            weight_getter
        )

    # ========================================================
    # Provider 信息
    # ========================================================

    def info(
        self,
    ) -> Dict[str, Any]:
        """
        返回 Provider 当前状态。
        """

        return {
            "version": self.VERSION,

            "has_adaptive_weight":
                self.adaptive_weight
                is not None,

            "has_weight_getter":
                self.weight_getter
                is not None,

            "static_weight_count":
                len(
                    self.weights
                ),

            "fallback_equal":
                self.fallback_equal,

            "normalize":
                self.normalize,

            "min_weight":
                self.min_weight,

            "max_weight":
                self.max_weight,
        }