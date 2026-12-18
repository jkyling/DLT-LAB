"""Targeted regression tests for the DLT-LAB V5.3.3 score adapter fix.

Copy this file into tests/ after replacing score_engine/model_adapter.py.
Run: pytest -q tests/test_model_adapter.py -q
"""
from __future__ import annotations

import random

import pytest

from models.bayesian_model import BayesianModel
from models.frequency_model import FrequencyModel
from models.hot_model import HotModel
from models.omission_model import OmissionModel
from models.trend_model import TrendModel
from score_engine.model_adapter import ModelAdapter


def _features(draw_count: int = 120) -> dict:
    rng = random.Random(20261017)
    history = []
    for issue in range(draw_count):
        history.append({
            "issue": str(26000 + issue),
            "front": sorted(rng.sample(range(1, 36), 5)),
            "back": sorted(rng.sample(range(1, 13), 2)),
        })

    frequency = {"front": {n: 0 for n in range(1, 36)},
                 "back": {n: 0 for n in range(1, 13)}}
    omission = {"front": {}, "back": {}}

    for draw in history:
        for n in draw["front"]:
            frequency["front"][n] += 1
        for n in draw["back"]:
            frequency["back"][n] += 1

    for zone, maximum in (("front", 35), ("back", 12)):
        for n in range(1, maximum + 1):
            gap = len(history)
            for index in range(len(history) - 1, -1, -1):
                if n in history[index][zone]:
                    gap = len(history) - 1 - index
                    break
            omission[zone][n] = gap

    return {
        "version": "1.0.0",
        "draw_count": len(history),
        "frequency": frequency,
        "omission": omission,
        "hot_cold": {
            "front": {"hot": [], "warm": [], "cold": []},
            "back": {"hot": [], "warm": [], "cold": []},
        },
        "history": history,
        "latest": history[-1],
    }


def _assert_front_score_map(value: object) -> None:
    assert isinstance(value, dict)
    assert set(value.keys()) == set(range(1, 36))
    assert all(isinstance(score, (int, float)) for score in value.values())
    assert all(float(score) == float(score) for score in value.values())


@pytest.mark.parametrize(
    "name,model",
    [
        ("hot", HotModel()),
        ("omission", OmissionModel()),
        ("frequency", FrequencyModel()),
        ("trend", TrendModel()),
        ("bayesian", BayesianModel()),
    ],
)
def test_number_models_receive_per_number_features(name, model):
    adapter = ModelAdapter()
    result = adapter.predict(name, model, _features())
    _assert_front_score_map(result)


def test_normalizer_handles_hot_cold_underscore_without_treating_categories_as_numbers():
    features = _features()
    normalized = ModelAdapter._normalize_features(features)

    assert "hot_cold" in normalized
    assert "hot" in normalized
    assert set(normalized["hot"].keys()) == set(range(1, 36))
    assert all("hot_score" in item and "frequency" in item
               for item in normalized["hot"].values())
    # The source FeaturePipeline dict must remain unchanged.
    assert "hot" not in features


def test_candidate_models_are_deferred_instead_of_called_with_whole_feature_dict():
    class MustNotRunInHistoryStage:
        def predict(self, _value):
            raise AssertionError("candidate model ran in history-prediction stage")

    adapter = ModelAdapter()
    for name in ("interval", "sum", "consecutive", "distribution"):
        result = adapter.predict(name, MustNotRunInHistoryStage(), _features())
        assert result["status"] == "candidate_stage"
        assert result["model"] == name


def test_random_model_receives_number_space_not_full_feature_dict():
    class RandomStub:
        def predict(self, values):
            assert values == list(range(1, 36))
            return {n: float(n) for n in values}

    result = ModelAdapter().predict("random", RandomStub(), _features())
    _assert_front_score_map(result)
