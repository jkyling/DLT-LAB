"""
DLT-LAB V5.2
Model Fusion Engine

职责：
1. 接收多个模型结果
2. 清洗模型输出
3. 按模型权重进行融合
4. 生成统一的号码综合评分
5. 保留模型支持信息

注意：
本模块不负责：
- 概率校准
- 投注方案
- 预算计算
- 胆拖计算
"""

import math
from collections import defaultdict


class ModelFusionEngine:
    """多模型融合引擎"""

    def __init__(
        self,
        registry=None,
        model_weights=None
    ):
        self.registry = registry
        self.model_weights = model_weights or {}

    # ============================================================
    # 权重
    # ============================================================

    def get_weight(self, model_name):
        """获取模型权重"""

        model_name = str(
            model_name
        ).strip().lower()

        # 手工权重优先
        if model_name in self.model_weights:
            try:
                weight = float(
                    self.model_weights[model_name]
                )

                return max(weight, 0.0)

            except (TypeError, ValueError):
                pass

        # Registry 权重
        if self.registry is not None:

            model = self.registry.get(
                model_name
            )

            if model:
                try:
                    return max(
                        float(
                            model.get(
                                "weight",
                                1.0
                            )
                        ),
                        0.0
                    )
                except (
                    TypeError,
                    ValueError
                ):
                    pass

        return 1.0

    # ============================================================
    # 安全转换数字
    # ============================================================

    @staticmethod
    def _to_float(value):
        """安全转换 float"""

        try:
            value = float(value)

            if not math.isfinite(value):
                return None

            return value

        except (
            TypeError,
            ValueError
        ):
            return None

    # ============================================================
    # 提取模型结果
    # ============================================================

    def _extract_scores(
        self,
        result
    ):
        """
        将模型输出统一转换为：

        {
            number: score
        }

        支持：

        dict
        list
        tuple
        """

        scores = {}

        if result is None:
            return scores

        # --------------------------------------------------------
        # dict
        # --------------------------------------------------------

        if isinstance(result, dict):

            # 直接：
            # {8: 91.2, 26: 88.1}
            direct = True

            for key, value in result.items():

                number = self._to_float(key)
                score = self._to_float(value)

                if (
                    number is None
                    or score is None
                ):
                    direct = False
                    break

                if number.is_integer():
                    number = int(number)

                scores[number] = score

            if direct and scores:
                return scores

            # ----------------------------------------------------
            # 常见结构
            # ----------------------------------------------------

            candidate_keys = [
                "scores",
                "numbers",
                "prediction",
                "predictions",
                "result",
                "data",
                "output",
            ]

            for key in candidate_keys:

                if key in result:

                    nested = self._extract_scores(
                        result[key]
                    )

                    if nested:
                        return nested

            # ----------------------------------------------------
            # 单号码结构
            # ----------------------------------------------------

            number = (
                result.get("number")
                or result.get("num")
            )

            score = (
                result.get("score")
                or result.get("value")
                or result.get("probability")
            )

            number = self._to_float(number)
            score = self._to_float(score)

            if (
                number is not None
                and score is not None
            ):

                if number.is_integer():
                    number = int(number)

                return {
                    number: score
                }

            return {}

        # --------------------------------------------------------
        # list / tuple
        # --------------------------------------------------------

        if isinstance(
            result,
            (list, tuple)
        ):

            for item in result:

                if isinstance(
                    item,
                    dict
                ):

                    number = (
                        item.get("number")
                        or item.get("num")
                    )

                    score = (
                        item.get("score")
                        or item.get("value")
                        or item.get("probability")
                    )

                    number = self._to_float(
                        number
                    )

                    score = self._to_float(
                        score
                    )

                    if (
                        number is not None
                        and score is not None
                    ):

                        if number.is_integer():
                            number = int(number)

                        scores[number] = score

                elif isinstance(
                    item,
                    (list, tuple)
                ) and len(item) >= 2:

                    number = self._to_float(
                        item[0]
                    )

                    score = self._to_float(
                        item[1]
                    )

                    if (
                        number is not None
                        and score is not None
                    ):

                        if number.is_integer():
                            number = int(number)

                        scores[number] = score

            return scores

        return {}

    # ============================================================
    # 融合
    # ============================================================

    def fuse(
        self,
        model_results
    ):
        """
        融合多个模型结果。

        参数：

        {
            "hot": {...},
            "trend": {...},
            "bayesian": {...}
        }

        返回：

        {
            number: {
                "score": ...,
                "support_count": ...,
                "support_models": [...]
            }
        }
        """

        if not isinstance(
            model_results,
            dict
        ):
            return {}

        total_scores = defaultdict(float)
        total_weights = defaultdict(float)

        support_models = defaultdict(list)

        # --------------------------------------------------------
        # 遍历模型
        # --------------------------------------------------------

        for model_name, result in model_results.items():

            scores = self._extract_scores(
                result
            )

            if not scores:
                continue

            weight = self.get_weight(
                model_name
            )

            if weight <= 0:
                continue

            for number, score in scores.items():

                # 分数不能为负
                score = max(
                    float(score),
                    0.0
                )

                total_scores[number] += (
                    score * weight
                )

                total_weights[number] += weight

                support_models[number].append(
                    str(model_name)
                )

        # --------------------------------------------------------
        # 生成结果
        # --------------------------------------------------------

        fused = {}

        for number in total_scores:

            denominator = (
                total_weights[number]
            )

            if denominator <= 0:
                continue

            score = (
                total_scores[number]
                / denominator
            )

            fused[number] = {
                "number": number,
                "score": round(
                    score,
                    6
                ),
                "support_count": len(
                    support_models[number]
                ),
                "support_models": list(
                    dict.fromkeys(
                        support_models[number]
                    )
                ),
            }

        # --------------------------------------------------------
        # 排名
        # --------------------------------------------------------

        ranked = sorted(
            fused.values(),
            key=lambda x: x["score"],
            reverse=True
        )

        for rank, item in enumerate(
            ranked,
            start=1
        ):
            item["rank"] = rank

        return {
            item["number"]: item
            for item in ranked
        }

    # ============================================================
    # calculate 兼容接口
    # ============================================================

    def calculate(
        self,
        model_results
    ):
        """calculate 是 fuse 的兼容接口"""

        return self.fuse(
            model_results
        )

    # ============================================================
    # transform
    # ============================================================

    def transform(
        self,
        model_results
    ):
        """兼容接口"""

        return self.fuse(
            model_results
        )

    # ============================================================
    # 批量融合
    # ============================================================

    def fuse_multiple(
        self,
        model_results
    ):
        """兼容批量调用"""

        return self.fuse(
            model_results
        )


# ================================================================
# 兼容旧调用
# ================================================================

def fuse_model_results(
    model_results,
    model_weights=None,
    registry=None
):
    """
    函数式接口。

    方便旧代码直接调用。
    """

    engine = ModelFusionEngine(
        registry=registry,
        model_weights=model_weights
    )

    return engine.fuse(
        model_results
    )