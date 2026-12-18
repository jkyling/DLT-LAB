# -*- coding: utf-8 -*-
"""DLT-LAB V5.3.3 - ScorePredictor model adapter.

This adapter bridges FeaturePipeline's current feature schema
(frequency/omission/front-back/hot_cold/history) and the legacy number-level
models. Combination-level models are explicitly deferred to candidate scoring
instead of being called with the entire feature dictionary.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Optional

from models.model_adapter import ModelAdapter as CandidateModelAdapter


class ModelAdapter:
    """Adapter used by ``ScorePredictor``; preserves candidate-stage support."""

    VERSION = "5.3.3"

    _NUMBER_MODELS = {"hot", "omission", "trend", "frequency", "bayesian", "random"}
    _CANDIDATE_STAGE_MODELS = {
        "interval", "sum", "consecutive", "distribution", "combination", "monte_carlo"
    }

    def __init__(self) -> None:
        self._candidate_adapter = CandidateModelAdapter()

    @staticmethod
    def _as_int_key_map(value: Any, *, zone: str = "front") -> dict[int, Any]:
        """Return the requested zone as a mapping with integer number keys."""
        if not isinstance(value, Mapping):
            return {}

        # FeaturePipeline currently returns {'front': {...}, 'back': {...}}.
        zone_value = value.get(zone)
        if isinstance(zone_value, Mapping):
            value = zone_value
        elif "front" in value or "back" in value:
            return {}

        result: dict[int, Any] = {}
        for key, item in value.items():
            try:
                number = int(key)
            except (TypeError, ValueError):
                continue
            if 1 <= number <= 35:
                result[number] = item
        return result

    @classmethod
    def _number_feature_map(
        cls,
        features: Mapping[str, Any],
        source_key: str,
        feature_name: str,
    ) -> dict[int, dict[str, float]]:
        """Convert front-zone scalar values into the shape legacy models expect."""
        raw = cls._as_int_key_map(features.get(source_key), zone="front")
        result: dict[int, dict[str, float]] = {}
        for number, value in raw.items():
            if isinstance(value, Mapping):
                value = value.get(feature_name, value.get("value", 0.0))
            try:
                numeric = float(value)
            except (TypeError, ValueError):
                continue
            result[number] = {feature_name: numeric}
        return result

    @classmethod
    def _build_hot_feature_map(cls, features: Mapping[str, Any]) -> dict[int, dict[str, float]]:
        """Build per-number hot features without confusing hot/cold category lists
        with per-number data.

        Raw frequency counts are scaled to 0..20 because HotModel caps its
        frequency component at 20. ``hot_score`` is min-max normalized to 0..1.
        """
        raw = features.get("hot")
        existing = cls._as_int_key_map(raw, zone="front")
        if existing and all(
            isinstance(item, Mapping) and "hot_score" in item
            for item in existing.values()
        ):
            return {
                number: {
                    "hot_score": cls._safe_float(item.get("hot_score"), 0.0),
                    "frequency": cls._safe_float(item.get("frequency"), 0.0),
                }
                for number, item in existing.items()
            }

        freq_raw = cls._as_int_key_map(features.get("frequency"), zone="front")
        frequencies: dict[int, float] = {}
        for number, value in freq_raw.items():
            try:
                frequencies[number] = float(value)
            except (TypeError, ValueError):
                continue

        # Compatibility with older per-number hotcold feature maps.
        if not frequencies:
            hotcold = features.get("hotcold")
            old_map = cls._as_int_key_map(hotcold, zone="front")
            if old_map and all(isinstance(v, Mapping) for v in old_map.values()):
                result = {}
                for number, item in old_map.items():
                    result[number] = {
                        "hot_score": cls._safe_float(item.get("hot_score"), 0.0),
                        "frequency": cls._safe_float(item.get("frequency"), 0.0),
                    }
                return result
            return {}

        low = min(frequencies.values())
        high = max(frequencies.values())
        span = high - low
        max_frequency = max(high, 0.0)
        result: dict[int, dict[str, float]] = {}
        for number, frequency in frequencies.items():
            hot_score = (frequency - low) / span if span > 0 else 0.5
            scaled_frequency = (frequency / max_frequency * 20.0) if max_frequency > 0 else 0.0
            result[number] = {
                "hot_score": max(0.0, min(1.0, hot_score)),
                "frequency": max(0.0, min(20.0, scaled_frequency)),
            }
        return result

    @classmethod
    def _build_trend_feature_map(cls, features: Mapping[str, Any]) -> dict[int, dict[str, float]]:
        """Use supplied trend values if available; otherwise derive a bounded,
        relative recent-vs-prior frequency change from historical front draws.

        TrendModel thresholds are 0.05, 0.10 and 0.20, so this produces a
        dimensionless relative change, clamped to [-1, 1]. If history is too
        short to compare two periods, an empty map is returned rather than
        silently inventing a trend.
        """
        supplied = features.get("trend")
        supplied_map = cls._as_int_key_map(supplied, zone="front")
        if supplied_map:
            normalized: dict[int, dict[str, float]] = {}
            for number, value in supplied_map.items():
                if isinstance(value, Mapping):
                    value = value.get("trend_score", value.get("score", 0.0))
                try:
                    trend_score = float(value)
                except (TypeError, ValueError):
                    continue
                normalized[number] = {"trend_score": max(-1.0, min(1.0, trend_score))}
            if normalized:
                return normalized

        history = features.get("history")
        if not isinstance(history, (list, tuple)) or len(history) < 4:
            return {}

        valid_draws = []
        for draw in history:
            if not isinstance(draw, Mapping):
                continue
            front = draw.get("front")
            if not isinstance(front, (list, tuple, set)):
                continue
            numbers = set()
            for item in front:
                try:
                    number = int(item)
                except (TypeError, ValueError):
                    continue
                if 1 <= number <= 35:
                    numbers.add(number)
            valid_draws.append(numbers)

        if len(valid_draws) < 4:
            return {}

        window = min(50, max(5, len(valid_draws) // 5))
        window = min(window, len(valid_draws) // 2)
        recent = valid_draws[-window:]
        prior = valid_draws[:-window]
        if not recent or not prior:
            return {}

        result: dict[int, dict[str, float]] = {}
        # Mild smoothing avoids a zero baseline when a number has not appeared
        # in the earlier window.
        for number in range(1, 36):
            recent_count = sum(number in draw for draw in recent)
            prior_count = sum(number in draw for draw in prior)
            recent_rate = (recent_count + 1.0) / (len(recent) + 7.0)
            prior_rate = (prior_count + 1.0) / (len(prior) + 7.0)
            relative_change = (recent_rate - prior_rate) / prior_rate if prior_rate > 0 else 0.0
            result[number] = {
                "trend_score": max(-1.0, min(1.0, relative_change))
            }
        return result

    @staticmethod
    def _safe_float(value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return float(default)

    @classmethod
    def _normalize_features(cls, features: Any) -> dict:
        result = dict(features) if isinstance(features, Mapping) else {}

        # Preserve the raw FeaturePipeline key and offer a legacy spelling.
        hot_cold = result.get("hot_cold")
        if isinstance(hot_cold, Mapping):
            result.setdefault("hotcold", hot_cold)

        # Only interpret old ``hotcold`` as a per-number feature map if it is
        # not the modern {'front': {'hot': [...], ...}, 'back': ...} category map.
        old_hotcold = result.get("hotcold")
        if isinstance(old_hotcold, Mapping) and not ("front" in old_hotcold or "back" in old_hotcold):
            result.setdefault("hot", old_hotcold)
            result.setdefault("frequency", old_hotcold)

        result.setdefault("numbers", list(range(1, 36)))
        if "history" not in result:
            result["history"] = None

        # Add normalized per-number views while preserving the raw front/back
        # structures for other pipeline components.
        built_hot = cls._build_hot_feature_map(result)
        if built_hot:
            result["hot"] = built_hot
        built_trend = cls._build_trend_feature_map(result)
        if built_trend:
            result["trend"] = built_trend

        return result

    def _predict_legacy(self, name: str, model: Any, features: dict) -> Any:
        model_name = str(name or "").strip().lower()

        # Combination models are candidate scorers; running them against the
        # historical feature dictionary is the wrong interface.
        if model_name in self._CANDIDATE_STAGE_MODELS:
            return {
                "status": "candidate_stage",
                "message": f"模型 {model_name} 在候选组合评分阶段执行",
                "model": model_name,
            }

        if model_name == "random":
            predict = getattr(model, "predict", None)
            if not callable(predict):
                raise ValueError("RandomModel 缺少 predict 接口")
            return predict(features.get("numbers", list(range(1, 36))))

        if model_name == "bayesian":
            frequency = self._number_feature_map(features, "frequency", "frequency")
            hot = self._build_hot_feature_map(features)
            trend = self._build_trend_feature_map(features)
            if not frequency or not hot or not trend:
                raise ValueError(
                    "BayesianModel 需要有效的 frequency、hot 和 trend 逐号码特征"
                )
            predict = getattr(model, "predict", None)
            if not callable(predict):
                raise ValueError("BayesianModel 缺少 predict 接口")
            return predict(frequency, hot, trend)

        if model_name == "hot":
            feature = self._build_hot_feature_map(features)
        elif model_name == "omission":
            feature = self._number_feature_map(features, "omission", "omission")
        elif model_name == "frequency":
            feature = self._number_feature_map(features, "frequency", "frequency")
        elif model_name == "trend":
            feature = self._build_trend_feature_map(features)
        else:
            # Preserve compatibility for injected/custom legacy models, but do
            # not use this fallback for known models with defined feature APIs.
            predict = getattr(model, "predict", None)
            if callable(predict):
                return predict(features)
            raise ValueError(f"模型 {model_name} 缺少可用 predict 接口")

        if not feature:
            raise ValueError(f"模型 {model_name} 缺少有效的逐号码特征")

        predict = getattr(model, "predict", None)
        if not callable(predict):
            raise ValueError(f"模型 {model_name} 缺少 predict 接口")
        return predict(feature)

    def predict(
        self,
        name: str,
        model: Any,
        features: Any,
        *,
        candidate: Any = None,
        context: Any = None,
    ) -> Any:
        """Run either legacy history prediction or V5.3 candidate scoring."""
        source = dict(features) if isinstance(features, Mapping) else {}
        if context is not None and isinstance(context, Mapping):
            if source.get("history") is None and context.get("history") is not None:
                source["history"] = context.get("history")
        normalized = self._normalize_features(source)

        if candidate is not None:
            return self._candidate_adapter.predict(
                name,
                model,
                normalized,
                candidate=candidate,
                context=context,
            )

        return self._predict_legacy(name, model, normalized)
