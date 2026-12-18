# -*- coding: utf-8 -*-
"""
DLT-LAB V5.3.0
Model Adapter

职责
------------------------------------------------------------
统一模型输入接口，并在“候选组合”场景下把已有 Feature
转换为模型可直接使用的、候选相关的评分结果。

设计原则
------------------------------------------------------------
1. 不修改既有模型实现。
2. 保留旧版 predict(name, model, features) 接口。
3. 对号码模型返回可被 ModelFusionEngine 识别的统一结果：
       {
           "score": float,
           "front": {number: score, ...},
           "detail": {...},
       }
4. 对组合模型直接针对 candidate 计算 score。
5. 无法安全推导时，保留原模型调用作为 fallback。
6. 不把“模型相对评分”宣称为真实中奖概率。
"""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


class ModelAdapter:
    """DLT-LAB 模型输入适配层 V5.3.0。"""

    VERSION = "5.3.0"

    FEATURE_MAPPING = {
        "hot": ("hot", "hotcold"),
        "frequency": ("frequency", "hotcold"),
        "omission": ("omission",),
        "trend": ("trend",),
        "interval": ("interval",),
        "sum": ("sum",),
        "consecutive": ("consecutive",),
        "distribution": ("distribution",),
        "random": ("numbers", "candidate_numbers", "history"),
        "bayesian": ("frequency", "hot", "trend"),
        "monte_carlo": ("history",),
        "combination": ("candidate",),
    }

    NUMBER_MODELS = {
        "hot",
        "frequency",
        "omission",
        "trend",
        "bayesian",
    }

    STRUCTURE_MODELS = {
        "interval",
        "sum",
        "consecutive",
        "distribution",
        "combination",
        "monte_carlo",
    }

    RANDOM_MODELS = {"random"}

    # ------------------------------------------------------------
    # 基础工具
    # ------------------------------------------------------------

    @staticmethod
    def _safe_float(value: Any) -> Optional[float]:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(number):
            return None
        return number

    @classmethod
    def _number(cls, value: Any) -> Optional[int]:
        number = cls._safe_float(value)
        if number is None or not number.is_integer():
            return None
        return int(number)

    @classmethod
    def _candidate_parts(cls, candidate: Any) -> Tuple[List[int], List[int]]:
        if not isinstance(candidate, Mapping):
            return [], []

        def clean(values: Any) -> List[int]:
            if values is None:
                return []
            if isinstance(values, (str, bytes)):
                values = [values]
            try:
                iterable = list(values)
            except TypeError:
                iterable = [values]
            result: List[int] = []
            seen = set()
            for value in iterable:
                number = cls._number(value)
                if number is None or number in seen:
                    continue
                seen.add(number)
                result.append(number)
            return result

        front = clean(
            candidate.get("front")
            or candidate.get("front_numbers")
            or candidate.get("numbers")
            or []
        )
        back = clean(
            candidate.get("back")
            or candidate.get("back_numbers")
            or []
        )
        return sorted(front), sorted(back)

    @classmethod
    def _candidate_numbers(cls, candidate: Any) -> List[int]:
        front, back = cls._candidate_parts(candidate)
        return front + back

    @staticmethod
    def _feature_value(features: Mapping[str, Any], name: str) -> Any:
        for key in ModelAdapter.FEATURE_MAPPING.get(name, (name,)):
            if key in features:
                return features[key]
        return None

    @staticmethod
    def _normalize_score_map(values: Mapping[Any, Any]) -> Dict[int, float]:
        cleaned: Dict[int, float] = {}
        for key, value in values.items():
            try:
                number = int(float(key))
            except (TypeError, ValueError):
                if isinstance(value, Mapping):
                    try:
                        number = int(float(value.get("number", value.get("num"))))
                    except (TypeError, ValueError):
                        continue
                else:
                    continue

            raw = value
            if isinstance(value, Mapping):
                raw = value.get(
                    "score",
                    value.get(
                        "final_score",
                        value.get(
                            "probability",
                            value.get("value", 0.0),
                        ),
                    ),
                )
            score = ModelAdapter._safe_float(raw)
            if score is None:
                continue
            cleaned[number] = score
        return cleaned

    @classmethod
    def _extract_score_map(cls, result: Any) -> Dict[int, float]:
        if isinstance(result, Mapping):
            if isinstance(result.get("numbers"), list):
                return cls._extract_score_list(result["numbers"])
            if isinstance(result.get("front"), Mapping):
                return cls._normalize_score_map(result["front"])
            return cls._normalize_score_map(result)
        if isinstance(result, list):
            return cls._extract_score_list(result)
        return {}

    @classmethod
    def _extract_score_list(cls, values: Sequence[Any]) -> Dict[int, float]:
        result: Dict[int, float] = {}
        for item in values:
            if not isinstance(item, Mapping):
                continue
            raw_number = item.get("number", item.get("num"))
            number = cls._number(raw_number)
            if number is None:
                continue
            raw_score = item.get(
                "score",
                item.get(
                    "final_score",
                    item.get("probability", item.get("value")),
                ),
            )
            score = cls._safe_float(raw_score)
            if score is None:
                continue
            result[number] = score
        return result

    @staticmethod
    def _mean(values: Iterable[float], default: float = 0.0) -> float:
        clean = []
        for value in values:
            try:
                clean.append(float(value))
            except (TypeError, ValueError):
                continue
        return sum(clean) / len(clean) if clean else float(default)

    @staticmethod
    def _bounded(value: float, low: float = 0.0, high: float = 100.0) -> float:
        return round(min(max(float(value), low), high), 6)

    # ------------------------------------------------------------
    # Feature 标准化
    # ------------------------------------------------------------

    @classmethod
    def normalize_features(
        cls,
        features: Any,
        candidate: Any = None,
        context: Any = None,
    ) -> Dict[str, Any]:
        """
        给当前 Adapter 建立稳定的特征上下文。

        hotcold 同时暴露为 hot/frequency，避免历史代码使用不同键名
        导致模型直接报“未找到特征”。
        """
        result: Dict[str, Any]
        if isinstance(features, Mapping):
            result = dict(features)
        else:
            result = {}

        hotcold = result.get("hotcold")
        if isinstance(hotcold, Mapping):
            result.setdefault("hot", hotcold)
            result.setdefault("frequency", hotcold)

        if candidate is not None:
            result.setdefault("candidate", candidate)

        if context is not None:
            result.setdefault("context", context)
            if isinstance(context, Mapping):
                history = context.get("history")
                if history is not None:
                    result.setdefault("history", history)

        # random 模型需要号码空间；优先提供完整前区空间。
        result.setdefault("numbers", list(range(1, 36)))
        result.setdefault("candidate_numbers", cls._candidate_numbers(candidate))
        return result

    # ------------------------------------------------------------
    # 号码模型
    # ------------------------------------------------------------

    @classmethod
    def _predict_number_model(
        cls,
        name: str,
        model: Any,
        features: Mapping[str, Any],
        candidate: Any,
    ) -> Optional[Dict[str, Any]]:
        feature = cls._feature_value(features, name)
        if feature is None:
            return None

        # Bayesian 是三个 feature 的多参数接口。
        if name == "bayesian":
            frequency = cls._feature_value(features, "frequency")
            hot = cls._feature_value(features, "hot")
            trend = cls._feature_value(features, "trend")
            if frequency is None or hot is None or trend is None:
                return None
            raw = model.predict(frequency, hot, trend)
        else:
            raw = model.predict(feature)

        score_map = cls._extract_score_map(raw)
        if not score_map:
            return None

        front, _ = cls._candidate_parts(candidate)
        candidate_scores = [score_map[n] for n in front if n in score_map]
        if not candidate_scores:
            # Candidate 缺失时，返回整体号码图供上游使用。
            return {
                "score": cls._mean(score_map.values()),
                "front": score_map,
                "detail": {
                    "type": "number_map",
                    "model": name,
                    "number_count": len(score_map),
                },
            }

        # 候选评分使用入选号码平均值；同时保留完整号码图。
        score = cls._mean(candidate_scores)
        return {
            "score": cls._bounded(score),
            "front": score_map,
            "detail": {
                "type": "number_candidate",
                "model": name,
                "selected_numbers": list(front),
                "selected_scores": {
                    n: score_map[n] for n in front if n in score_map
                },
                "covered": len(candidate_scores),
            },
        }

    # ------------------------------------------------------------
    # 组合模型
    # ------------------------------------------------------------

    @classmethod
    def _predict_structure_model(
        cls,
        name: str,
        model: Any,
        features: Mapping[str, Any],
        candidate: Any,
    ) -> Optional[Dict[str, Any]]:
        front, back = cls._candidate_parts(candidate)
        if not front:
            return None

        # SumModel：优先使用 score_sum()，不伪造 feature 列表。
        if name == "sum":
            method = getattr(model, "score_sum", None)
            if callable(method):
                score = method(sum(front))
            else:
                raw = model.predict([{"sum": sum(front)}])
                values = cls._extract_score_list(raw)
                score = cls._mean(values.values())
            return {
                "score": cls._bounded(score),
                "detail": {"type": "structure", "sum": sum(front)},
            }

        # IntervalModel：根据候选重新计算前区 5 段结构。
        if name == "interval":
            method = getattr(model, "score_structure", None)
            if not callable(method):
                return None
            buckets = [0, 0, 0, 0, 0]
            for number in front:
                if 1 <= number <= 7:
                    buckets[0] += 1
                elif 8 <= number <= 14:
                    buckets[1] += 1
                elif 15 <= number <= 21:
                    buckets[2] += 1
                elif 22 <= number <= 28:
                    buckets[3] += 1
                elif 29 <= number <= 35:
                    buckets[4] += 1
            structure = "-".join(str(x) for x in buckets)
            score = method(structure)
            return {
                "score": cls._bounded(score),
                "detail": {"type": "structure", "structure": structure},
            }

        # ConsecutiveModel：直接根据候选形成 feature。
        if name == "consecutive":
            method = getattr(model, "score_consecutive", None)
            if not callable(method):
                return None
            groups: List[List[int]] = []
            current: List[int] = []
            for number in front:
                if not current or number == current[-1] + 1:
                    current.append(number)
                else:
                    if len(current) >= 2:
                        groups.append(current)
                    current = [number]
            if len(current) >= 2:
                groups.append(current)
            lengths = [len(group) for group in groups]
            feature = {
                "groups": groups,
                "lengths": lengths,
                "max_length": max(lengths) if lengths else 0,
                "count": len(groups),
                "has_two": any(x >= 2 for x in lengths),
                "has_three": any(x >= 3 for x in lengths),
            }
            score = method(feature)
            return {
                "score": cls._bounded(score),
                "detail": {"type": "structure", **feature},
            }

        # DistributionModel：候选奇偶结构直接评分。
        if name == "distribution":
            method = getattr(model, "score_odd_even", None)
            if not callable(method):
                return None
            odd = sum(1 for n in front if n % 2 == 1)
            even = len(front) - odd
            score = method(odd, even)
            return {
                "score": cls._bounded(score),
                "detail": {
                    "type": "structure",
                    "odd": odd,
                    "even": even,
                    "odd_even": f"{odd}:{even}",
                },
            }

        # CombinationModel：number_score 用候选前区基础热度/频率的平均值。
        if name == "combination":
            method = getattr(model, "predict", None)
            if not callable(method):
                return None
            hot = cls._feature_value(features, "hot")
            if isinstance(hot, Mapping):
                base_scores = []
                for number in front:
                    item = hot.get(number, hot.get(str(number), {}))
                    if isinstance(item, Mapping):
                        hs = cls._safe_float(item.get("hot_score"))
                        freq = cls._safe_float(item.get("frequency"))
                        if hs is not None:
                            value = hs * 70.0
                            if freq is not None:
                                value += min(freq, 20.0) / 20.0 * 30.0
                            base_scores.append(value)
                number_score = cls._mean(base_scores, 50.0)
            else:
                number_score = 50.0
            score = method(front, number_score)
            return {
                "score": cls._bounded(score),
                "detail": {
                    "type": "structure",
                    "number_score": number_score,
                    "sum": sum(front),
                },
            }

        # Monte Carlo 本身是随机模拟模型；在候选评分阶段，优先使用其
        # deterministic score_combination()，避免为了给一个候选评分而再次
        # 生成大量随机组合。
        if name == "monte_carlo":
            method = getattr(model, "score_combination", None)
            if callable(method):
                score = method(front)
                return {
                    "score": cls._bounded(score),
                    "detail": {"type": "structure", "deterministic": True},
                }
            return None

        return None

    # ------------------------------------------------------------
    # Random 基准模型
    # ------------------------------------------------------------

    @classmethod
    def _predict_random_model(
        cls,
        model: Any,
        features: Mapping[str, Any],
        candidate: Any,
    ) -> Optional[Dict[str, Any]]:
        numbers = features.get("numbers", list(range(1, 36)))
        try:
            raw = model.predict(numbers)
        except Exception:
            return None
        score_map = cls._extract_score_map(raw)
        if not score_map:
            return None
        front, _ = cls._candidate_parts(candidate)
        selected = [score_map[n] for n in front if n in score_map]
        return {
            "score": cls._bounded(cls._mean(selected, cls._mean(score_map.values(), 50.0))),
            "front": score_map,
            "detail": {
                "type": "baseline",
                "candidate_dependent": bool(selected),
            },
        }

    # ------------------------------------------------------------
    # 统一入口
    # ------------------------------------------------------------

    def info(self) -> Dict[str, Any]:
        """Return adapter capabilities without running any model."""
        return {
            "version": self.VERSION,
            "name": "ModelAdapter",
            "role": "candidate_scoring",
            "number_models": sorted(self.NUMBER_MODELS),
            "structure_models": sorted(self.STRUCTURE_MODELS),
            "random_models": sorted(self.RANDOM_MODELS),
        }

    def predict(
        self,
        name: str,
        model: Any,
        features: Any,
        *,
        candidate: Any = None,
        context: Any = None,
    ) -> Any:
        """
        统一模型调用接口。

        兼容旧调用：
            predict(name, model, features)

        V5.3 候选评分调用：
            predict(name, model, features, candidate=candidate, context=context)
        """
        model_name = str(name or "").strip().lower()
        normalized = self.normalize_features(features, candidate, context)

        # 当前 ModelFusionEngine 会把候选放进 features["candidate"]，
        # 这里自动回收，兼容关键字 candidate 与旧接口。
        if candidate is None:
            embedded_candidate = normalized.get("candidate")
            if embedded_candidate is not None:
                candidate = embedded_candidate

        if context is None:
            embedded_context = normalized.get("context")
            if embedded_context is not None:
                context = embedded_context

        # 优先进入 V5.3 候选适配逻辑。
        if candidate is not None:
            if model_name in self.NUMBER_MODELS:
                result = self._predict_number_model(
                    model_name, model, normalized, candidate
                )
                if result is not None:
                    return result

            if model_name in self.STRUCTURE_MODELS:
                result = self._predict_structure_model(
                    model_name, model, normalized, candidate
                )
                if result is not None:
                    return result

            if model_name in self.RANDOM_MODELS:
                result = self._predict_random_model(
                    model, normalized, candidate
                )
                if result is not None:
                    return result

        # --------------------------------------------------------
        # 旧版/直接预测 fallback
        # --------------------------------------------------------
        if model_name == "bayesian":
            frequency = self._feature_value(normalized, "frequency")
            hot = self._feature_value(normalized, "hot")
            trend = self._feature_value(normalized, "trend")
            if frequency is not None and hot is not None and trend is not None:
                return model.predict(frequency, hot, trend)

        if model_name == "monte_carlo":
            simulate = getattr(model, "simulate", None)
            if callable(simulate):
                return simulate()

        if model_name == "combination":
            return {
                "status": "candidate_stage",
                "message": "组合模型将在候选号码池生成后执行",
            }

        feature = self._feature_value(normalized, model_name)
        if feature is not None:
            predict_method = getattr(model, "predict", None)
            if callable(predict_method):
                return predict_method(feature)

        # 最后尝试模型自身常见接口。
        score_method = getattr(model, "score", None)
        if callable(score_method):
            if candidate is not None:
                try:
                    return score_method(candidate, context=context)
                except TypeError:
                    return score_method(candidate)

        predict_method = getattr(model, "predict", None)
        if callable(predict_method):
            try:
                return predict_method(normalized)
            except TypeError:
                if candidate is not None:
                    return predict_method(candidate)

        evaluate = getattr(model, "evaluate", None)
        if callable(evaluate) and candidate is not None:
            try:
                return evaluate(candidate, context=context)
            except TypeError:
                return evaluate(candidate)

        if callable(model) and candidate is not None:
            try:
                return model(candidate, context=context)
            except TypeError:
                return model(candidate)

        raise ValueError(f"未知模型或模型接口不可用: {model_name}")
