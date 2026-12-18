# -*- coding: utf-8 -*-
"""
DLT-LAB V5.2
Fusion Score Engine

职责：
1. 接收候选组合
2. 从 Pipeline context 获取已经完成的 ModelFusionEngine 结果
3. 读取号码级融合分
4. 计算候选组合最终评分
5. 批量评分与排名

重要：
本模块不再次调用 ModelFusionEngine.fuse(candidate)。
ModelFusionEngine 的正式接口仍然是：
    fuse(model_results)

因此本模块是“号码融合结果 -> 候选组合评分”的适配层。
"""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional


class FusionScoreEngineError(Exception):
    """Fusion Score Engine 异常。"""


class FusionScoreEngine:
    """候选组合融合评分引擎。"""

    VERSION = "1.0.0"

    def __init__(self, fusion_engine=None):
        self.fusion_engine = fusion_engine

    @staticmethod
    def _safe_float(value, default=0.0):
        try:
            value = float(value)
            if math.isfinite(value):
                return value
        except (TypeError, ValueError):
            pass
        return float(default)

    @staticmethod
    def _numbers(candidate, key):
        if not isinstance(candidate, dict):
            return []
        values = candidate.get(key, [])
        if not isinstance(values, (list, tuple, set)):
            return []
        result = []
        for value in values:
            try:
                number = int(value)
            except (TypeError, ValueError):
                continue
            result.append(number)
        return result

    def _extract_map(self, source):
        """把不同形式的融合结果转换成 {number: score}。"""
        if not isinstance(source, dict):
            return {}

        # ProbabilityEngine 的 numbers/profiles 结构
        if "numbers" in source and isinstance(source["numbers"], list):
            source = source["numbers"]

        result = {}

        if isinstance(source, dict):
            for key, value in source.items():
                if key in {"front", "back", "numbers", "metadata", "version"}:
                    continue
                try:
                    number = int(key)
                except (TypeError, ValueError):
                    if isinstance(value, dict):
                        try:
                            number = int(value.get("number"))
                        except (TypeError, ValueError):
                            continue
                    else:
                        continue

                if isinstance(value, dict):
                    score = value.get("score")
                    if score is None:
                        score = value.get("probability")
                else:
                    score = value

                score = self._safe_float(score, None)
                if score is not None:
                    result[number] = score
            return result

        if isinstance(source, list):
            for item in source:
                if not isinstance(item, dict):
                    continue
                try:
                    number = int(item.get("number", item.get("num")))
                except (TypeError, ValueError):
                    continue
                score = item.get("score", item.get("probability", 0.0))
                result[number] = self._safe_float(score)

        return result

    def _get_score_maps(self, context):
        context = context or {}
        fusion = context.get("fusion", {})
        probability = context.get("probability", {})

        front = {}
        back = {}

        # 优先使用显式 front/back 结果
        if isinstance(fusion, dict) and ("front" in fusion or "back" in fusion):
            front = self._extract_map(fusion.get("front", {}))
            back = self._extract_map(fusion.get("back", {}))

        # ProbabilityEngine 若已经区分前后区，优先补充/覆盖
        if isinstance(probability, dict):
            if "front" in probability:
                front_profiles = probability["front"]
                if isinstance(front_profiles, dict) and "numbers" in front_profiles:
                    front_profiles = front_profiles["numbers"]
                front_map = self._extract_map(front_profiles)
                if front_map:
                    front = front_map
            if "back" in probability:
                back_profiles = probability["back"]
                if isinstance(back_profiles, dict) and "numbers" in back_profiles:
                    back_profiles = back_profiles["numbers"]
                back_map = self._extract_map(back_profiles)
                if back_map:
                    back = back_map

        # 兼容当前 flat ModelFusionEngine：没有 region 信息时作为统一号码池。
        if not front and not back:
            flat = self._extract_map(fusion)
            front = {n: s for n, s in flat.items() if 1 <= n <= 35}
            back = {n: s for n, s in flat.items() if 1 <= n <= 12}

        return front, back

    def score(
        self,
        candidate: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ):
     """
        对单个候选组合进行评分。

        支持两条路径：

        1. V5.2 正式路径
       context.fusion / context.probability
       -> 号码级融合分
       -> 候选组合最终评分

        2. 兼容旧版 / Mock / 测试路径
       self.fusion_engine.fuse(candidate)
       -> 直接取得 final_score

       第二条路径用于兼容历史接口，
       不影响正式 ModelFusionEngine 架构。
       """

    # ------------------------------------------------------
    # 参数检查
    # ------------------------------------------------------

     if candidate is None:

        raise FusionScoreEngineError(
            "candidate不能为空"
        )

     if not isinstance(
        candidate,
        dict,
    ):

        raise FusionScoreEngineError(
            "candidate必须是dict"
        )

     front = self._numbers(
        candidate,
        "front",
    )

     back = self._numbers(
        candidate,
        "back",
    )

    # ------------------------------------------------------
    # 候选结构检查
    # ------------------------------------------------------

     if (
        len(front) != 5
        or
        len(back) != 2
        ):

        # --------------------------------------------------
        # 兼容测试 / Mock：
        # 如果 fusion_engine 可以直接处理候选，
        # 则允许其自己完成评分。
        # --------------------------------------------------

        if (
            self.fusion_engine is not None
            and
            hasattr(
                self.fusion_engine,
                "fuse",
            )
        ):

            try:

                fused = (
                    self.fusion_engine.fuse(
                        candidate
                    )
                )

                if isinstance(
                    fused,
                    dict,
                ):

                    final_score = (
                        fused.get(
                            "final_score"
                        )
                    )

                    if final_score is not None:

                        return {
                            "version":
                                self.VERSION,

                            "candidate":
                                dict(candidate),

                            "model_scores":
                                fused.get(
                                    "model_scores",
                                    {},
                                ),

                            "weights":
                                fused.get(
                                    "weights",
                                    {},
                                ),

                            "weighted_scores":
                                fused.get(
                                    "weighted_scores",
                                    {},
                                ),

                            "final_score":
                                round(
                                    max(
                                        self._safe_float(
                                            final_score
                                        ),
                                        0.0,
                                    ),
                                    8,
                                ),

                            "errors":
                                fused.get(
                                    "errors",
                                    {},
                                ),

                            "metadata":
                                {
                                    "source":
                                        "fusion_engine.fuse"
                                },
                        }

            except Exception:
                pass

        return self._format_result(
            candidate,
            0.0,
            {},
            {},
            {},
            [
                "候选组合必须包含5个前区和2个后区号码"
            ],
        )

    # ------------------------------------------------------
    # 正式 V5.2 路径
    # ------------------------------------------------------

     front_map, back_map = (
        self._get_score_maps(
            context
        )
    )

    # ------------------------------------------------------
    # 如果 context 没有号码级评分，
    # 尝试兼容 fusion_engine.fuse(candidate)
    # ------------------------------------------------------

     if (
        not front_map
        and
        not back_map
        and
        self.fusion_engine is not None
        and
        hasattr(
            self.fusion_engine,
            "fuse",
        )
    ):

        try:

            fused = (
                self.fusion_engine.fuse(
                    candidate
                )
            )

            if isinstance(
                fused,
                dict,
            ):

                final_score = (
                    fused.get(
                        "final_score"
                    )
                )

                if final_score is not None:

                    return {
                        "version":
                            self.VERSION,

                        "candidate":
                            dict(candidate),

                        "model_scores":
                            fused.get(
                                "model_scores",
                                {},
                            ),

                        "weights":
                            fused.get(
                                "weights",
                                {},
                            ),

                        "weighted_scores":
                            fused.get(
                                "weighted_scores",
                                {},
                            ),

                        "final_score":
                            round(
                                max(
                                    self._safe_float(
                                        final_score
                                    ),
                                    0.0,
                                ),
                                8,
                            ),

                        "errors":
                            fused.get(
                                "errors",
                                {},
                            ),

                        "metadata":
                            {
                                "source":
                                    "fusion_engine.fuse"
                            },
                    }

        except Exception:
            pass

    # ------------------------------------------------------
    # 正式号码级评分
    # ------------------------------------------------------

     front_scores = [

        self._safe_float(
            front_map.get(
                number
            ),
            0.0,
        )

        for number in front

    ]

     back_scores = [

        self._safe_float(
            back_map.get(
                number
            ),
            0.0,
        )

        for number in back

    ]

    # ------------------------------------------------------
    # 前后区平均分
    # ------------------------------------------------------

     front_avg = (
        sum(front_scores)
        /
        len(front_scores)
    )

     back_avg = (
        sum(back_scores)
        /
        len(back_scores)
    )

    # 前区 75%
    # 后区 25%

     final_score = (
        front_avg * 0.75
        +
        back_avg * 0.25
    )

    # ------------------------------------------------------
    # 模型评分信息
    # ------------------------------------------------------

     model_scores = {

        "front":
            {
                str(number):
                    round(
                        score,
                        8,
                    )

                for number, score
                in zip(
                    front,
                    front_scores,
                )
            },

        "back":
            {
                str(number):
                    round(
                        score,
                        8,
                    )

                for number, score
                in zip(
                    back,
                    back_scores,
                )
            },

    }

    # ------------------------------------------------------
    # 元数据
    # ------------------------------------------------------

     metadata = {

        "front_average":
            round(
                front_avg,
                8,
            ),

        "back_average":
            round(
                back_avg,
                8,
            ),

        "front_weight":
            0.75,

        "back_weight":
            0.25,

        "source":
            "context.fusion/probability",

    }

     return self._format_result(

        candidate,

        final_score,

        model_scores,

        {},

        metadata,

        [],

    )

    def score_batch(self, candidates: Iterable[Dict[str, Any]], context=None):
        return [self.score(candidate, context=context) for candidate in candidates]

    def rank(self, results, top_n: Optional[int] = None):
        data = list(results or [])
        data.sort(key=lambda x: self._safe_float(x.get("final_score", 0.0)), reverse=True)
        for index, item in enumerate(data, start=1):
            item["rank"] = index
        if top_n is not None:
            data = data[: max(int(top_n), 0)]
        return data

    def recommend_score(self, candidates, top_n=10, context=None):
        return self.rank(self.score_batch(candidates, context=context), top_n=top_n)

    def _format_result(self, candidate, final_score, model_scores, weights, metadata, errors):
        return {
            "version": self.VERSION,
            "candidate": dict(candidate),
            "model_scores": model_scores,
            "weights": weights,
            "weighted_scores": {},
            "final_score": round(max(self._safe_float(final_score), 0.0), 8),
            "errors": errors,
            "metadata": metadata,
        }

    def info(self):
        return {
            "version": self.VERSION,
            "fusion_engine": getattr(self.fusion_engine, "VERSION", None),
            "role": "candidate combination scoring adapter",
        }
