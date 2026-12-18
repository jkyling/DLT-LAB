"""
DLT-LAB V5.1

Model Fusion Engine V1.1
============================================================

职责：

    Candidate
        ↓
    Feature Context
        ↓
    ModelAdapter
        ↓
    Multiple Models
        ↓
    Model Scores
        ↓
    Adaptive Weight Provider
        ↓
    Weighted Score
        ↓
    Final Score

本模块不负责：

    - 模型训练
    - Feature Pipeline
    - Candidate Generation
    - Budget
    - Recommendation
    - Validator

核心职责：

    1. 统一调用模型
    2. 统一模型输出
    3. 获取模型权重
    4. 计算加权分数
    5. 输出融合结果
"""

from __future__ import annotations

import math
from typing import (
    Any,
    Dict,
    Iterable,
    Optional,
)
from models.model_adapter import ModelAdapter

# ============================================================
# Exception
# ============================================================


class ModelFusionError(Exception):
    """
    Model Fusion Engine 专用异常。
    """

    pass


# ============================================================
# Model Fusion Engine
# ============================================================


class ModelFusionEngine:
    """
    DLT-LAB 多模型融合引擎 V1.1。
    """

    VERSION = "1.0.0"

    # ========================================================
    # 初始化
    # ========================================================

    def __init__(
        self,
        models: Optional[
            Dict[str, Any]
        ] = None,
        weight_provider=None,
        *,
        adapter=None,
        strict: bool = False,
    ):
        """
        Parameters
        ----------
        models:
            模型字典。

        weight_provider:
            AdaptiveWeightProvider。

        adapter:
            ModelAdapter。
            如果没有传入，则自动创建。

        strict:
            True:
                任意模型失败直接抛异常。

            False:
                单个模型失败时跳过。
        """

        self.models = dict(
    models or {}
)


        self.weight_provider = (
    weight_provider
)


        self.adapter = (
            adapter
            if adapter is not None
            else ModelAdapter()
        )


        self.strict = bool(
    strict
)

    # ========================================================
    # Callable
    # ========================================================

    def __call__(
        self,
        candidate,
        context=None,
    ):
        """
        Engine Callable 接口。
        """

        return self.fuse(
            candidate,
            context=context,
        )

    # ========================================================
    # 主融合接口
    # ========================================================

    def fuse(
        self,
        candidate,
        context: Optional[
            Dict[str, Any]
        ] = None,
        model_names: Optional[
            Iterable[str]
        ] = None,
    ) -> Dict[str, Any]:
        """
        执行多模型融合。

        Parameters
        ----------
        candidate:
            当前候选组合。

        context:
            模型输入上下文。

            推荐结构：

                {
                    "features": {
                        "hot": ...,
                        "omission": ...,
                        "trend": ...,
                        ...
                    }
                }

        model_names:
            指定参与融合的模型。

        Returns
        -------
        dict
        """

        # ----------------------------------------------------
        # 基础检查
        # ----------------------------------------------------

        if candidate is None:
            raise ModelFusionError(
                "candidate不能为空"
            )

        context = dict(
            context or {}
        )

        # ----------------------------------------------------
        # 选择模型
        # ----------------------------------------------------

        selected_names = (
            self._select_model_names(
                model_names
            )
        )

        if not selected_names:

            raise ModelFusionError(
                "没有可用模型"
            )

        # ----------------------------------------------------
        # 获取 Feature Context
        # ----------------------------------------------------

        features = self._extract_features(
            context
        )

        # ----------------------------------------------------
        # 模型评分
        # ----------------------------------------------------

        model_scores = {}

        errors = {}

        for name in selected_names:

            model = self.models.get(
                name
            )

            # ----------------------------------------------
            # 模型不存在
            # ----------------------------------------------

            if model is None:

                errors[name] = (
                    "模型不存在"
                )

                if self.strict:

                    raise ModelFusionError(
                        f"模型不存在: {name}"
                    )

                continue

            # ----------------------------------------------
            # 调用模型
            # ----------------------------------------------

            try:

                result = (
                    self._score_model(
                        name=name,
                        model=model,
                        candidate=candidate,
                        features=features,
                        context=context,
                    )
                )

                score = (
                    self._to_float(
                        result,
                        name,
                    )
                )

                model_scores[name] = (
                    score
                )

            except Exception as exc:

                errors[name] = str(
                    exc
                )

                if self.strict:

                    raise ModelFusionError(
                        f"模型{name}计算失败: {exc}"
                    ) from exc

        # ----------------------------------------------------
        # 所有模型失败
        # ----------------------------------------------------

        if not model_scores:

            raise ModelFusionError(
                "所有模型均无法计算分数"
            )

        # ----------------------------------------------------
        # 获取权重
        # ----------------------------------------------------

        weights = (
            self._get_weights(
                list(
                    model_scores.keys()
                ),
                context,
            )
        )

        # ----------------------------------------------------
        # 加权分数
        # ----------------------------------------------------

        weighted_scores = {}

        for name, score in (
            model_scores.items()
        ):

            weight = float(
                weights.get(
                    name,
                    0.0,
                )
            )

            weighted_scores[name] = (
                score * weight
            )

        # ----------------------------------------------------
        # Final Score
        # ----------------------------------------------------

        final_score = sum(
            weighted_scores.values()
        )

        # ----------------------------------------------------
        # 输出
        # ----------------------------------------------------

        return {

            "version":
                self.VERSION,

            "candidate":
                candidate,

            "model_scores":
                dict(
                    model_scores
                ),

            "weights":
                dict(
                    weights
                ),

            "weighted_scores":
                dict(
                    weighted_scores
                ),

            "final_score":
                float(
                    final_score
                ),

            "model_count":
                len(
                    model_scores
                ),

            "errors":
                dict(
                    errors
                ),

            "metadata": {

                "strict":
                    self.strict,

                "adapter":
                    self.adapter.__class__.__name__,

                "requested_model_count":
                    len(
                        selected_names
                    ),

                "successful_model_count":
                    len(
                        model_scores
                    ),

                "failed_model_count":
                    len(
                        errors
                    ),
            },
        }

    # ========================================================
    # Feature Context
    # ========================================================

    @staticmethod
    def _extract_features(
        context,
    ):
        """
        提取统一 Feature Context。

        支持：

            context["features"]

        如果没有 features，
        则把整个 context 当作 features。

        这样可以兼容旧代码。
        """

        if not isinstance(
            context,
            dict,
        ):
            return {}

        features = context.get(
            "features"
        )

        if isinstance(
            features,
            dict,
        ):
            return features

        return context

    # ========================================================
    # 选择模型
    # ========================================================

    def _select_model_names(
        self,
        model_names=None,
    ):
        """
        获取参与融合的模型名称。
        """

        if model_names is None:

            return list(
                self.models.keys()
            )

        names = []

        for name in model_names:

            if name is None:
                continue

            name = str(
                name
            ).strip()

            if (
                name
                and name not in names
            ):

                names.append(
                    name
                )

        return names

    # ========================================================
    # 模型评分
    # ========================================================

    def _score_model(
        self,
        name,
        model,
        candidate,
        features,
        context,
    ):
        """
        统一模型调用入口。

        支持：

        1. ModelAdapter
        2. score()
        3. predict()
        4. evaluate()
        5. callable

        """

        adapter_features = dict(
            features or {}
        )

        if "candidate" not in adapter_features:
            adapter_features["candidate"] = candidate

        if "context" not in adapter_features:
            adapter_features["context"] = context


        # ==================================================
        # 优先 Adapter
        # ==================================================

        if self.adapter is not None:

            try:

                result = self.adapter.predict(
                    name,
                    model,
                    adapter_features,
                )

                if result is not None:

                    return result

            except Exception:

                pass



        # ==================================================
        # score接口
        # ==================================================

        score_method = getattr(
            model,
            "score",
            None,
        )

        if callable(score_method):

            try:

                return score_method(
                    candidate,
                    context=context,
                )

            except TypeError:

                return score_method(
                    candidate
                )



        # ==================================================
        # predict接口
        # ==================================================

        predict_method = getattr(
            model,
            "predict",
            None,
        )

        if callable(predict_method):

            try:

                return predict_method(
                    adapter_features
                )

            except TypeError:

                return predict_method(
                    candidate
                )



        # ==================================================
        # evaluate接口
        # ==================================================

        evaluate_method = getattr(
            model,
            "evaluate",
            None,
        )

        if callable(evaluate_method):

            try:

                return evaluate_method(
                    candidate,
                    context=context,
                )

            except TypeError:

                return evaluate_method(
                    candidate
                )



        # ==================================================
        # callable模型
        # ==================================================

        if callable(model):

            try:

                return model(
                    candidate,
                    context=context,
                )

            except TypeError:

                return model(
                    candidate
                )


        raise ModelFusionError(
            f"模型{name}没有可用接口"
        )
    # ========================================================
    # 获取权重
    # ========================================================

    def _get_weights(
        self,
        model_names,
        context,
    ):
        """
        获取模型权重。

        优先：

            AdaptiveWeightProvider

        没有 Provider：

            等权
        """

        provider = (
            self.weight_provider
        )

        # ----------------------------------------------------
        # 没有 Provider
        # ----------------------------------------------------

        if provider is None:

            return self._equal_weights(
                model_names
            )

        # ----------------------------------------------------
        # Provider.get_weights
        # ----------------------------------------------------

        method = getattr(
            provider,
            "get_weights",
            None,
        )

        if callable(method):

            result = (
                self._call_weight_provider(
                    method,
                    model_names,
                    context,
                )
            )

            if result:

                return (
                    self._prepare_provider_weights(
                        result,
                        model_names,
                    )
                )

        # ----------------------------------------------------
        # Provider callable
        # ----------------------------------------------------

        if callable(provider):

            result = (
                self._call_weight_provider(
                    provider,
                    model_names,
                    context,
                )
            )

            if result:

                return (
                    self._prepare_provider_weights(
                        result,
                        model_names,
                    )
                )

        # ----------------------------------------------------
        # fallback
        # ----------------------------------------------------

        return self._equal_weights(
            model_names
        )

    # ========================================================
    # Weight Provider 调用
    # ========================================================

    @staticmethod
    def _call_weight_provider(
        method,
        model_names,
        context=None,
    ):
        """
        兼容不同 Provider 接口。

        支持：

            get_weights(
                model_names,
                context
            )

            get_weights(
                model_names,
                context=context
            )

            get_weights(
                model_names
            )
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
        )

        last_error = None

        for attempt in attempts:

            try:

                return attempt()

            except TypeError as exc:

                last_error = exc

        if last_error is not None:

            raise last_error

        return {}

    # ========================================================
    # Provider 权重处理
    # ========================================================

    @staticmethod
    def _prepare_provider_weights(
        weights,
        model_names,
    ):
        """
        处理 Provider 返回的权重。

        原则：

        1. 当前模型不存在的权重补0
        2. 非法权重变成0
        3. 负权重变成0
        4. 已归一化权重保持
        5. 不重新执行 AdaptiveWeightProvider
           的 min/max 规则
        """

        if not isinstance(
            weights,
            dict,
        ):

            return (
                ModelFusionEngine
                ._equal_weights(
                    model_names
                )
            )

        result = {}

        for name in model_names:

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

                value = 0.0

            if value < 0:

                value = 0.0

            result[name] = (
                value
            )

        total = sum(
            result.values()
        )

        # ----------------------------------------------------
        # 无有效权重
        # ----------------------------------------------------

        if total <= 0:

            return (
                ModelFusionEngine
                ._equal_weights(
                    model_names
                )
            )

        # ----------------------------------------------------
        # 已归一化
        # ----------------------------------------------------

        if abs(
            total - 1.0
        ) < 1e-9:

            return result

        # ----------------------------------------------------
        # Provider 自己管理权重
        # ----------------------------------------------------

        return result

    # ========================================================
    # 兼容旧接口
    # ========================================================

    @staticmethod
    def _normalize_weights(
        weights,
        model_names,
    ):
        """
        保留旧接口。

        不重新执行 Provider 权重策略。
        """

        return (
            ModelFusionEngine
            ._prepare_provider_weights(
                weights,
                model_names,
            )
        )

    # ========================================================
    # 等权
    # ========================================================

    @staticmethod
    def _equal_weights(
        model_names,
    ):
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
            name:
                value
            for name in names
        }

    # ========================================================
    # Score 转换
    # ========================================================

    @staticmethod
    def _to_float(
        value,
        model_name,
    ):
        """
        将模型结果转换为 float。

        支持：

            0.8

            {
                "score": 0.8
            }

            {
                "final_score": 0.8
            }

            {
                "value": 0.8
            }
        """

        # ----------------------------------------------------
        # dict
        # ----------------------------------------------------

        if isinstance(
            value,
            dict,
        ):

            if "score" in value:

                value = value[
                    "score"
                ]

            elif (
                "final_score"
                in value
            ):

                value = value[
                    "final_score"
                ]

            elif "value" in value:

                value = value[
                    "value"
                ]

            else:

                raise ModelFusionError(
                    f"模型{model_name}"
                    "返回结果缺少score"
                )

        # ----------------------------------------------------
        # Monte Carlo 特殊情况
        # ----------------------------------------------------

        if isinstance(
            value,
            (list, tuple),
        ):

            raise ModelFusionError(
                f"模型{model_name}"
                "返回的是组合列表，"
                "不能直接作为单候选score"
            )

        # ----------------------------------------------------
        # float
        # ----------------------------------------------------

        try:

            result = float(
                value
            )

        except (
            TypeError,
            ValueError,
        ) as exc:

            raise ModelFusionError(
                f"模型{model_name}"
                f"返回的score无效: {value}"
            ) from exc

        if not math.isfinite(result):
            raise ModelFusionError(
                f"模型{model_name}"
                f"返回的score不是有限数: {result}"
            )

        return result

    # ========================================================
    # 注册模型
    # ========================================================

    def register_model(
        self,
        name: str,
        model,
    ):
        """
        注册模型。
        """

        if not name:

            raise ModelFusionError(
                "模型名称不能为空"
            )

        if model is None:

            raise ModelFusionError(
                "模型不能为空"
            )

        self.models[
            str(name)
        ] = model

    # ========================================================
    # 删除模型
    # ========================================================

    def remove_model(
        self,
        name: str,
    ):
        """
        删除模型。
        """

        self.models.pop(
            name,
            None,
        )

    # ========================================================
    # 获取模型
    # ========================================================

    def get_model(
        self,
        name: str,
    ):
        """
        获取指定模型。
        """

        return self.models.get(
            name
        )

    # ========================================================
    # 获取模型名称
    # ========================================================

    def get_model_names(
        self,
    ):
        """
        获取全部模型名称。
        """

        return list(
            self.models.keys()
        )

    # ========================================================
    # 获取 Adapter
    # ========================================================

    def get_adapter(self):
        """
        获取当前 ModelAdapter。
        """

        return self.adapter

    # ========================================================
    # Engine 信息
    # ========================================================

    def info(
        self,
    ):
        """
        返回 Engine 状态。
        """

        return {

            "version":
                self.VERSION,

            "model_count":
                len(
                    self.models
                ),

            "models":
                list(
                    self.models.keys()
                ),

            "adapter":
                self.adapter.__class__.__name__,

            "has_weight_provider":
                self.weight_provider
                is not None,

            "strict":
                self.strict,
        }