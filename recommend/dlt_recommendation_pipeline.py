# -*- coding: utf-8 -*-

"""
DLT-LAB V5.3.3
正式智能推荐 Pipeline

V5.3 BettingPlan：
    单式：预算 → 计算注数/金额 → 推荐
    胆拖：投注方案 → 计算注数/金额 → 锁定方案 → 推荐

正式架构：

History
    ↓
ScorePredictor
    ↓
ModelFusionEngine
    ↓
ProbabilityEngine
    ↓
AdaptiveWeight
    ↓
CandidateGenerator
    ↓
FusionScoreEngine
    ↓
RecommendationEngine
    ↓
RecommendationValidator
    ↓
TOP N

学习反馈：

Actual Draw
    ↓
LearningEngine
    ↓
LearningRepository
    ↓
PerformanceAnalyzer
    ↓
AdaptiveWeight
    ↓
下一期

正式 ModelFusionEngine：

score_engine.intelligence.model_fusion_engine.ModelFusionEngine
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations, islice
from typing import Any, Dict, List, Optional
import os
import traceback
import sys


# ============================================================
# 项目根目录
# ============================================================

BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


# ============================================================
# 正式核心组件
# ============================================================

from score_engine.model_loader import load_models
from score_engine.predictor import ScorePredictor
from feature.data_loader import load_history

from score_engine.intelligence.model_fusion_engine import (
    ModelFusionEngine
)

from score_engine.intelligence.probability_engine import (
    ProbabilityEngine
)

from score_engine.fusion_score_engine import (
    FusionScoreEngine
)


# ============================================================
# Learning
# ============================================================

from learning.learning_repository import (
    LearningRepository
)

from learning.performance_analyzer import (
    PerformanceAnalyzer
)

from learning.adaptive_weight import (
    AdaptiveWeight
)

from learning.learning_engine import (
    LearningEngine
)


# ============================================================
# Recommendation
# ============================================================

from recommend.candidate_generator import (
    CandidateGenerator
)

from recommend.official_rules import (
    DLTOfficialRules
)

from recommend.recommendation_engine import (
    RecommendationEngine
)

from recommend.recommendation_validator import (
    RecommendationValidator
)

# ============================================================
# V5.3 BettingPlan / Calculator
# ============================================================

from dlt_lab.domain.betting_plan import (
    BettingPlan,
)

from dlt_lab.calculator.dlt_calculator import (
    DLTCalculator,
)


# ============================================================
# Exception
# ============================================================

class PipelineError(Exception):
    """
    DLT-LAB Pipeline 异常。
    """

    pass


# ============================================================
# Pipeline Request
# ============================================================

@dataclass
class PipelineRequest:
    """
    一次推荐请求。

    V5.3：
        betting_plan 为正式投注方案入口。

    兼容：
        旧接口仍支持 budget / append / mode / dantuo_config。

    业务规则：
        1. 单式可以提前设置 budget。
        2. 胆拖不提前设置 budget。
        3. 胆拖金额由 BettingPlan + DLTCalculator 自动计算。
    """

    # 旧接口兼容。
    # V5.3 胆拖通过 betting_plan 进入时，budget 初始可以为 None。
    budget: Optional[float] = None

    append: bool = False

    mode: str = "single"

    top_n: int = 10

    # 旧胆拖配置继续保留，供旧接口兼容。
    dantuo_config: Optional[
        Dict[str, Any]
    ] = None

    nearest_budget: bool = True

    history: Optional[List[Any]] = None

    context: Optional[Dict[str, Any]] = None

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )

    # ========================================================
    # V5.3 正式投注方案
    # ========================================================

    betting_plan: Optional[BettingPlan] = None


# ============================================================
# Pipeline Result
# ============================================================

@dataclass
class PipelineResult:
    """
    一次完整推荐流水线结果。
    """

    success: bool

    budget: float

    append: bool

    mode: str

    recommendations: List[
        Dict[str, Any]
    ] = field(
        default_factory=list
    )

    candidate_count: int = 0

    selected_count: int = 0

    nearest_budget: Optional[
        float
    ] = None

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )

    errors: List[str] = field(
        default_factory=list
    )

    def to_dict(self):
        """
        转换为标准 dict。
        """

        return {
            "success":
                self.success,

            "budget":
                self.budget,

            "append":
                self.append,

            "mode":
                self.mode,

            "recommendations":
                list(
                    self.recommendations
                ),

            "candidate_count":
                self.candidate_count,

            "selected_count":
                self.selected_count,

            "nearest_budget":
                self.nearest_budget,

            "metadata":
                dict(
                    self.metadata
                ),

            "errors":
                list(
                    self.errors
                ),
        }


# ============================================================
# Pipeline
# ============================================================

class DLTRecommendationPipeline:
    """
    DLT-LAB V5.3.3 正式智能推荐 Pipeline。
    """

    VERSION = "5.3.3"

    def __init__(
        self,
        db_path: Optional[str] = None,

        feature_pipeline=None,
        predictor=None,
        model_fusion_engine=None,
        probability_engine=None,
        final_scorer=None,
        number_scorer=None,
        scheme_generator=None,
        budget_optimizer=None,
        recommendation_engine=None,
        candidate_generator=None,
        learning_engine=None,
        validator=None,

        adaptive_weight=None,
        repository=None,
        performance_analyzer=None,

        fusion_score_engine=None,

        version_info=None,
        **kwargs,
    ):
        """
        V5.2 依赖注入。

        允许测试环境、旧代码以及正式运行环境
        注入已有组件。

        没有注入的组件使用当前正式实现。
        """

        # --------------------------------------------------------
        # Learning
        # --------------------------------------------------------

        self.repository = (
            repository
            if repository is not None
            else LearningRepository(
                db_path=db_path
            )
        )

        self.performance_analyzer = (
            performance_analyzer
            if performance_analyzer is not None
            else PerformanceAnalyzer(
                repository=self.repository
            )
        )

        self.adaptive_weight = (
            adaptive_weight
            if adaptive_weight is not None
            else AdaptiveWeight(
                performance_analyzer=
                    self.performance_analyzer
            )
        )

        self.learning_engine = (
            learning_engine
            if learning_engine is not None
            else LearningEngine(repository=self.repository)
        )

        # --------------------------------------------------------
        # Predictor
        # --------------------------------------------------------

        self.feature_pipeline = (
            feature_pipeline
        )

        self.predictor = (
            predictor
            if predictor is not None
            else ScorePredictor()
        )

        # --------------------------------------------------------
        # Model Fusion
        #
        # 正式唯一入口
        # --------------------------------------------------------

        self.model_fusion_engine = (
            model_fusion_engine
            if model_fusion_engine is not None
            else ModelFusionEngine()
        )

        # 兼容 Pipeline 内旧属性名
        self.fusion_engine = (
            self.model_fusion_engine
        )

        # --------------------------------------------------------
        # Probability
        # --------------------------------------------------------

        self.probability_engine = (
            probability_engine
            if probability_engine is not None
            else ProbabilityEngine()
        )

        # --------------------------------------------------------
        # Candidate
        # --------------------------------------------------------

        self.candidate_generator = (
            candidate_generator
            if candidate_generator is not None
            else CandidateGenerator()
        )

        self.scheme_generator = (
            scheme_generator
        )

        self.budget_optimizer = (
            budget_optimizer
        )

        # --------------------------------------------------------
        # Fusion Score
        # --------------------------------------------------------

        self.fusion_score_engine = (
            fusion_score_engine
            if fusion_score_engine is not None
            else FusionScoreEngine(
                fusion_engine=
                    self.model_fusion_engine
            )
        )

        # --------------------------------------------------------
        # Recommendation
        # --------------------------------------------------------

        self.final_scorer = (
            final_scorer
        )

        self.number_scorer = (
            number_scorer
        )

        self.validator = (
            validator
            if validator is not None
            else RecommendationValidator()
        )

        self.recommendation_engine = (
            recommendation_engine
            if recommendation_engine is not None
            else RecommendationEngine(
                candidate_generator=
                    self.candidate_generator,

                final_scorer=
                    self.final_scorer,

                budget_optimizer=
                    self.budget_optimizer,

                model_fusion_engine=
                    self.model_fusion_engine,

                probability_engine=
                    self.probability_engine,

                adaptive_weight=
                    self.adaptive_weight,

                fusion_score_engine=
                    self.fusion_score_engine,
            )
        )

        # --------------------------------------------------------
        # Version
        # --------------------------------------------------------

        self.version_info = (
            dict(version_info)
            if version_info
            else {}
        )

        # --------------------------------------------------------
        # Runtime state
        # --------------------------------------------------------

        self.models = {}

        self.previous_weights = None

        self.last_predictions = None

        self.last_fusion = None

        self.last_probability = None

        self.last_weights = None

        self.last_candidates = None

        self.last_recommendations = None

        self.last_validated = None

        self.last_result = None

        self.last_context = None

    # ============================================================
    # Model Registry
    # ============================================================

    def load_model_registry(self):

        self.models = load_models()

        if (
            not isinstance(
                self.models,
                dict
            )
            or not self.models
        ):
            raise PipelineError(
                "模型注册表为空或格式错误"
            )

        return self.models

    # ============================================================
    # Features
    # ============================================================

    @staticmethod
    def _normalize_feature_context(features, history=None):
        """
        V5.2.3统一特征上下文。

        当前FeatureBuilder输出：
            hotcold / omission / interval / sum / consecutive / trend

        旧ModelAdapter部分模型读取：
            hot / frequency / ...

        因此保留原键，同时建立兼容别名。
        """
        if not isinstance(features, dict):
            return {"history": history}

        result = dict(features)
        hotcold = result.get("hotcold")

        if "hot" not in result and isinstance(hotcold, dict):
            result["hot"] = hotcold

        if "frequency" not in result and isinstance(hotcold, dict):
            result["frequency"] = hotcold

        if "history" not in result:
            result["history"] = history

        return result

    def _build_features(self, history):
        """
        V5.2.3优先使用显式FeaturePipeline；
        未注入时复用ScorePredictor内部Pipeline，
        避免把raw history直接传给ModelFusionEngine。
        """
        pipeline = self.feature_pipeline

        if pipeline is None:
            pipeline = getattr(self.predictor, "pipeline", None)

        if pipeline is None:
            return self._normalize_feature_context(history, history)

        for method_name in (
            "build",
            "transform",
            "run",
            "process",
        ):
            method = getattr(pipeline, method_name, None)
            if not callable(method):
                continue

            try:
                value = method(history)
                if value is not None:
                    return self._normalize_feature_context(value, history)
            except TypeError:
                continue
            except Exception:
                continue

        return self._normalize_feature_context(history, history)

    # ============================================================
    # Predictor
    # ============================================================

    def _run_predictor(
        self,
        features,
        history=None,
    ):
        """
        V5.2.3正式Predictor路径。

        对正式ScorePredictor，不再把已经生成的features
        当作history传入；直接复用它的FeaturePipeline与ModelAdapter，
        并把兼容别名写进features。
        """
        predictor = self.predictor
        if predictor is None:
            raise PipelineError("ScorePredictor 未配置")

        # 正式ScorePredictor兼容路径
        models = getattr(predictor, "models", None)
        adapter = getattr(predictor, "adapter", None)
        pipeline = getattr(predictor, "pipeline", None)

        if isinstance(models, dict) and adapter is not None and pipeline is not None:
            try:
                built = pipeline.build(history)
                built = self._normalize_feature_context(built, history)
                results = {}
                for name, model in models.items():
                    try:
                        results[name] = adapter.predict(
                            name,
                            model,
                            built,
                        )
                    except Exception as exc:
                        results[name] = {"error": str(exc)}
                return results
            except Exception:
                pass

        method = getattr(predictor, "predict", None)
        if not callable(method):
            raise PipelineError("ScorePredictor 缺少 predict 接口")

        # 自定义/Mock Predictor
        try:
            value = method(features)
            if value is not None:
                return value
        except TypeError:
            pass

        if history is not None:
            try:
                value = method(history)
                if value is not None:
                    return value
            except TypeError:
                pass

        raise PipelineError("ScorePredictor 没有返回结果")

    # ============================================================
    # Predictor Result -> Number Fusion
    # ============================================================

    @staticmethod
    def _extract_number_score_map(value):
        """尽可能提取 {number: score}。"""
        if isinstance(value, dict):
            if isinstance(value.get("numbers"), list):
                return DLTRecommendationPipeline._extract_number_score_map(
                    value["numbers"]
                )

            result = {}
            for key, item in value.items():
                if key in {
                    "front", "back", "numbers", "metadata",
                    "version", "errors", "status", "message",
                }:
                    continue
                try:
                    number = int(key)
                except (TypeError, ValueError):
                    if not isinstance(item, dict):
                        continue
                    try:
                        number = int(item.get("number", item.get("num")))
                    except (TypeError, ValueError):
                        continue

                if isinstance(item, dict):
                    score = item.get(
                        "score",
                        item.get(
                            "probability",
                            item.get("value", item.get("final_score")),
                        ),
                    )
                else:
                    score = item
                try:
                    score = float(score)
                except (TypeError, ValueError):
                    continue
                if 1 <= number <= 35:
                    result[number] = score
            return result

        if isinstance(value, list):
            result = {}
            for item in value:
                if not isinstance(item, dict):
                    continue
                try:
                    number = int(item.get("number", item.get("num")))
                except (TypeError, ValueError):
                    continue
                score = item.get(
                    "score",
                    item.get("probability", item.get("value", item.get("final_score"))),
                )
                try:
                    result[number] = float(score)
                except (TypeError, ValueError):
                    continue
            return result

        return {}

    @staticmethod
    def _normalize_number_scores(values):
        """模型内部Min-Max归一化到0~100，避免量纲不同。"""
        if not values:
            return {}
        nums = list(values.values())
        try:
            lo = min(nums)
            hi = max(nums)
        except (TypeError, ValueError):
            return {}
        if hi <= lo:
            return {number: 50.0 for number in values}
        return {
            number: (float(score) - lo) / (hi - lo) * 100.0
            for number, score in values.items()
        }

    @classmethod
    def _build_number_fusion(cls, predictor_result, weights, history=None):
        """
        将真正的号码级模型输出融合成前区/后区号码分。

        只接纳能明确落到号码的模型；
        和值、区间、连号等组合级模型留给候选阶段。
        """
        if not isinstance(predictor_result, dict):
            return None

        front = {}
        back = {}
        used_models = {}

        for name, value in predictor_result.items():
            model_name = str(name).strip().lower()
            if isinstance(value, dict) and value.get("error"):
                continue

            score_map = cls._extract_number_score_map(value)
            if not score_map:
                continue

            try:
                weight = float(weights.get(model_name, 0.0))
            except (TypeError, ValueError):
                weight = 0.0
            if weight <= 0:
                continue

            score_map = cls._normalize_number_scores(score_map)
            used_models[model_name] = weight
            for number, score in score_map.items():
                front[number] = front.get(number, 0.0) + score * weight

        total = sum(used_models.values())
        if total > 0:
            front = {number: score / total for number, score in front.items()}

        # 后区当前模型体系没有稳定的独立号码模型时，
        # 采用历史频率+1平滑，只作为后区基准，不冒充真实概率。
        if history:
            back_freq = {}
            for draw in history:
                if not isinstance(draw, dict):
                    continue
                for number in draw.get("back", []) or []:
                    try:
                        number = int(number)
                    except (TypeError, ValueError):
                        continue
                    back_freq[number] = back_freq.get(number, 0) + 1
            smooth = {n: float(back_freq.get(n, 0)) + 1.0 for n in range(1, 13)}
            total_back = sum(smooth.values())
            back = {n: value / total_back * 100.0 for n, value in smooth.items()}

        if not front and not back:
            return None

        return {
            "front": front,
            "back": back,
            "metadata": {
                "source": "predictor.model_results",
                "effective_models": list(used_models.keys()),
                "effective_weights": dict(used_models),
                "front_count": len(front),
                "back_count": len(back),
            },
        }

    # ============================================================
    # Model Fusion
    # ============================================================

    def _run_model_fusion(
        self,
        predictor_result,
        features=None,
        weights=None,
        context=None,
    ):
        """V5.2.3优先执行真正的号码级融合。"""
        fused = self._build_number_fusion(
            predictor_result,
            weights=weights or {},
            history=(context or {}).get("history") if isinstance(context, dict) else None,
        )
        if fused is not None:
            self.last_fusion = fused
            return fused

        # 注入式Mock/旧版 fallback
        if self.model_fusion_engine is None:
            result = predictor_result if isinstance(predictor_result, dict) else {}
            self.last_fusion = result
            return result

        try:
            result = self.fuse(
                predictor_result,
                weights=weights,
                context=context,
            )
        except Exception:
            result = {}

        self.last_fusion = result
        return result

    # ============================================================
    # Public Model Fusion API
    # ============================================================

    def fuse(
        self,
        model_results,
        weights=None,
        context=None,
    ):
        """
        ModelFusionEngine 统一兼容入口。

        支持正式接口：
            fuse(data, model_weights=..., context=...)

        兼容旧接口：
            fuse(data, weights)

        兼容测试 Mock：
            fuse(data)
        """
        if self.model_fusion_engine is None:
            result = (
                model_results
                if isinstance(model_results, dict)
                else {}
            )
            self.last_fusion = result
            return result

        if weights is None:
            try:
                weights = self.calculate_adaptive_weights()
            except Exception:
                weights = {}

        engine = self.model_fusion_engine

        # 正式 V5.2.1 接口
        try:
            result = engine.fuse(
                model_results,
                model_weights=weights,
                context=context,
            )
        except TypeError:
            # 旧版双参数接口
            try:
                result = engine.fuse(
                    model_results,
                    weights,
                )
            except TypeError:
                # 最小 Mock / 单参数接口
                result = engine.fuse(
                    model_results
                )

        if result is None:
            result = {}

        self.last_fusion = result
        return result

    # ============================================================
    # Probability
    # ============================================================

    def _run_probability(
        self,
        fusion_result,
        predictor_result=None,
        features=None,
    ):

        engine = (
            self.probability_engine
        )

        if engine is None:
            return fusion_result

        method = getattr(
            engine,
            "calculate",
            None
        )

        if not callable(method):

            method = getattr(
                engine,
                "transform",
                None
            )

        if not callable(method):
            return fusion_result

        try:
            result = method(
                fusion_result
            )

        except TypeError:

            result = method(
                fusion_result,
                predictor_result,
            )

        if result is None:
            raise PipelineError(
                "ProbabilityEngine 没有返回结果"
            )

        self.last_probability = result

        return result

    # ============================================================
    # Adaptive Weight
    # ============================================================

    @classmethod
    def _get_number_weight_model_names(cls, predictor_result):
        """????????????????????"""
        if not isinstance(predictor_result, dict):
            return []

        names = []
        for name, value in predictor_result.items():
            if isinstance(value, dict) and value.get("error"):
                continue
            if not cls._extract_number_score_map(value):
                continue

            normalized = str(name).strip().lower()
            if normalized and normalized not in names:
                names.append(normalized)

        return names

    def calculate_adaptive_weights(self, model_names=None):

        if model_names is None:
            if not self.models:
                self.load_model_registry()

            names = list(self.models.keys())
        else:
            if isinstance(model_names, str):
                model_names = [model_names]

            names = list(dict.fromkeys(
                str(name).strip().lower()
                for name in model_names
                if name is not None and str(name).strip()
            ))

        if not names:
            return {}

        engine = (
            self.adaptive_weight
        )

        if engine is None:
            return {}

        weights = engine.calculate_weights(
            model_names=names,
            previous_weights=
                self.previous_weights,
        )

        if not isinstance(
            weights,
            dict
        ):
            raise PipelineError(
                "AdaptiveWeight 返回格式错误"
            )

        weights = {
            str(name)
            .strip()
            .lower():
                float(value)

            for name, value
            in weights.items()
        }

        self.previous_weights = dict(
            weights
        )

        self.last_weights = dict(
            weights
        )

        return weights

    # ============================================================
    # Candidate Score Map
    # ============================================================

    @staticmethod
    def _profile_map(value):

        if isinstance(
            value,
            list
        ):

            result = {}

            for item in value:

                if not isinstance(
                    item,
                    dict
                ):
                    continue

                try:
                    number = int(
                        item.get(
                            "number",
                            item.get(
                                "num"
                            )
                        )
                    )
                except (
                    TypeError,
                    ValueError
                ):
                    continue

                score = item.get(
                    "score",
                    item.get(
                        "probability",
                        0.0
                    )
                )

                try:
                    result[
                        number
                    ] = float(
                        score
                    )
                except (
                    TypeError,
                    ValueError
                ):
                    continue

            return result

        if not isinstance(
            value,
            dict
        ):
            return {}

        if isinstance(
            value.get(
                "numbers"
            ),
            list
        ):

            return (
                DLTRecommendationPipeline
                ._profile_map(
                    value["numbers"]
                )
            )

        result = {}

        for key, item in value.items():

            try:
                number = int(key)

            except (
                TypeError,
                ValueError
            ):

                if isinstance(
                    item,
                    dict
                ):

                    try:
                        number = int(
                            item.get(
                                "number",
                                item.get(
                                    "num"
                                )
                            )
                        )
                    except (
                        TypeError,
                        ValueError
                    ):
                        continue

                else:
                    continue

            if isinstance(
                item,
                dict
            ):

                score = item.get(
                    "score",
                    item.get(
                        "probability",
                        0.0
                    )
                )

            else:

                score = item

            try:
                result[
                    number
                ] = float(score)

            except (
                TypeError,
                ValueError
            ):
                continue

        return result


    # ============================================================
    # Probability → Candidate Maps
    # ============================================================

    def _get_candidate_score_maps(
        self,
        fusion_result,
        probability_result,
    ):
        """
        提取候选生成所需的前区、后区号码分数。

        规则：
        1. 优先使用 ProbabilityEngine 提供的分数。
        2. 前区和后区独立回退到 fusion_result。
        3. 单侧缺失不会导致另一侧的融合分数丢失。
        4. 兼容旧版扁平号码分数结构。
        """
        front = {}
        back = {}

        # --------------------------------------------------------
        # 1. 优先读取概率引擎输出
        # --------------------------------------------------------
        if isinstance(probability_result, dict):
            if "front" in probability_result:
                front = self._profile_map(
                    probability_result["front"]
                )

            if "back" in probability_result:
                back = self._profile_map(
                    probability_result["back"]
                )

        # --------------------------------------------------------
        # 2. 分区融合结果：前后区独立回退
        # --------------------------------------------------------
        if (
            isinstance(fusion_result, dict)
            and (
                "front" in fusion_result
                or "back" in fusion_result
            )
        ):
            if not front:
                front = self._profile_map(
                    fusion_result.get("front", {})
                )

            if not back:
                back = self._profile_map(
                    fusion_result.get("back", {})
                )

        # --------------------------------------------------------
        # 3. 兼容旧版扁平号码分数
        #    仅补齐缺失的一侧，不覆盖已有有效分数。
        # --------------------------------------------------------
        elif not front or not back:
            flat = self._profile_map(
                fusion_result
            )

            if not front:
                front = {
                    number: score
                    for number, score in flat.items()
                    if 1 <= number <= 35
                }

            if not back:
                back = {
                    number: score
                    for number, score in flat.items()
                    if 1 <= number <= 12
                }

        return front, back

    # ============================================================
    # Candidate Generator
    # ============================================================

    def prepare_candidate_generator(
        self,
        history=None,
    ):

        if history is None:
            return

        setter = getattr(
            self.candidate_generator,
            "set_history",
            None
        )

        if callable(setter):

            setter(history)

    def _run_candidate_generator(
        self,
        schemes,
        request,
    ):

        generator = (
            self.candidate_generator
        )

        if generator is None:
            return self._flatten_schemes(
                schemes
            )

        for method_name in (
            "generate",
            "create",
            "build",
            "run",
        ):

            method = getattr(
                generator,
                method_name,
                None
            )

            if not callable(method):
                continue

            # --------------------------------------------
            # schemes
            # --------------------------------------------

            try:

                result = method(
                    schemes
                )

                if result is not None:
                    return result

            except TypeError:
                pass

            # --------------------------------------------
            # schemes + request
            # --------------------------------------------

            try:

                result = method(
                    schemes,
                    request
                )

                if result is not None:
                    return result

            except TypeError:
                pass

        return self._flatten_schemes(
            schemes
        )

    # ============================================================
    # 新 CandidateGenerator 接口
    # ============================================================

    def generate_candidates(
        self,
        fusion_result,
        probability_result,
        count=10000,
    ):

        front_scores, back_scores = (
            self._get_candidate_score_maps(
                fusion_result,
                probability_result,
            )
        )

        generator = (
            self.candidate_generator
        )

        if generator is None:
            return []

        # V5.2.3：先把模型融合结果转换成生成器可直接采样的概率池。
        # CandidateGenerator 当前接口仍是 generate(count, rank)，
        # 因此这里通过兼容属性注入，不改变旧接口。
        if front_scores:
            total_front = sum(max(float(v), 0.0) for v in front_scores.values())
            if total_front > 0:
                try:
                    generator._front_probability = {
                        int(n): max(float(v), 0.0) / total_front
                        for n, v in front_scores.items()
                    }
                except Exception:
                    pass

        if back_scores:
            total_back = sum(max(float(v), 0.0) for v in back_scores.values())
            if total_back > 0:
                try:
                    generator._back_probability = {
                        int(n): max(float(v), 0.0) / total_back
                        for n, v in back_scores.items()
                    }
                except Exception:
                    pass

        # 当前 V5.1 / V5.2
        try:

            result = generator.generate(
                front_scores,
                back_scores,
                count=count,
            )

            if result is not None:

                self.last_candidates = result

                return result

        except TypeError:
            pass

        # 旧接口
        try:

            result = generator.generate(
                count=count,
                rank=True,
            )

            if result is not None:

                self.last_candidates = result

                return result

        except TypeError:
            pass

        # 只接受 count
        try:

            result = generator.generate(
                count=count
            )

            if result is not None:

                self.last_candidates = result

                return result

        except TypeError:
            pass

        return []

    # ============================================================
    # Budget Optimizer
    # ============================================================

    def _run_budget_optimizer(
        self,
        candidates,
        request,
    ):

        optimizer = (
            self.budget_optimizer
        )

        if optimizer is None:
            return candidates

        for method_name in (
            "optimize",
            "select",
            "filter",
            "run",
        ):

            method = getattr(
                optimizer,
                method_name,
                None
            )

            if not callable(method):
                continue

            try:

                result = method(
                    candidates=candidates,
                    budget=request.budget,
                    append=request.append,
                    nearest=
                        request.nearest_budget,
                )

                if result is not None:
                    return result

            except TypeError:
                pass

            try:

                result = method(
                    candidates,
                    request.budget
                )

                if result is not None:
                    return result

            except TypeError:
                pass

        return candidates

    # ============================================================
    # Recommendation Engine
    # ============================================================

    def _run_recommendation_engine(
        self,
        candidates,
        request,
        context=None,
    ):

        engine = (
            self.recommendation_engine
        )

        if engine is None:

            return (
                self._normalize_recommendations(
                    candidates
                )
            )

        # --------------------------------------------------------
        # 正式 RecommendationEngine
        # --------------------------------------------------------

        method = getattr(
            engine,
            "recommend",
            None
        )

        if callable(method):

            try:

                result = method(
                    budget=request.budget,
                    append=request.append,
                    mode=request.mode,
                    top_n=request.top_n,
                    candidates=candidates,
                    context=context,
                )

                return (
                    self._normalize_recommendations(
                        result
                    )
                )

            except TypeError:
                pass

            # 兼容旧接口
            try:

                result = method(
                    candidates=candidates,
                    top_n=request.top_n,
                )

                return (
                    self._normalize_recommendations(
                        result
                    )
                )

            except TypeError:
                pass

        # --------------------------------------------------------
        # 旧接口
        # --------------------------------------------------------

        for method_name in (
            "generate",
            "select",
            "run",
        ):

            method = getattr(
                engine,
                method_name,
                None
            )

            if not callable(method):
                continue

            try:

                result = method(
                    candidates
                )

                return (
                    self._normalize_recommendations(
                        result
                    )
                )

            except TypeError:
                continue

        return (
            self._normalize_recommendations(
                candidates
            )
        )

    # ============================================================
    # Schemes
    # ============================================================

    def _generate_schemes(
        self,
        number_scores,
        request,
    ):

        generator = (
            self.scheme_generator
        )

        if generator is None:
            return number_scores

        mode = self._normalize_mode(
            request.mode
        )

        # --------------------------------------------
        # set_scores
        # --------------------------------------------

        if hasattr(
            generator,
            "set_scores"
        ):

            front = (
                self._convert_number_scores(
                    number_scores.get(
                        "front",
                        []
                    )
                )
            )

            back = (
                self._convert_number_scores(
                    number_scores.get(
                        "back",
                        []
                    )
                )
            )

            generator.set_scores(
                front_scores=front,
                back_scores=back,
            )

        # --------------------------------------------
        # single
        # --------------------------------------------

        if mode == "single":

            method = getattr(
                generator,
                "generate_single",
                None
            )

            if callable(method):

                return method(
                    count=max(
                        request.top_n * 5,
                        20
                    )
                )

        # --------------------------------------------
        # dantuo
        # --------------------------------------------

        if mode == "dantuo":

            config = (
                request.dantuo_config
                or
                {
                    "front_dan_count": 1,
                    "front_tuo_count": 4,
                    "back_dan_count": 0,
                    "back_tuo_count": 2,
                }
            )

            method = getattr(
                generator,
                "generate_dantuo",
                None
            )

            if callable(method):

                return method(
                    front_dan_count=
                        config.get(
                            "front_dan_count",
                            1
                        ),

                    front_tuo_count=
                        config.get(
                            "front_tuo_count",
                            4
                        ),

                    back_dan_count=
                        config.get(
                            "back_dan_count",
                            0
                        ),

                    back_tuo_count=
                        config.get(
                            "back_tuo_count",
                            2
                        ),

                    count=request.top_n,
                )

        # --------------------------------------------
        # mixed
        # --------------------------------------------

        if mode == "mixed":

            config = (
                request.dantuo_config
                or
                {
                    "front_dan_count": 1,
                    "front_tuo_count": 4,
                    "back_dan_count": 0,
                    "back_tuo_count": 2,
                }
            )

            method = getattr(
                generator,
                "generate_mixed",
                None
            )

            if callable(method):

                return method(
                    single_count=0,
                    dantuo_config=config,
                    single_scheme_count=
                        request.top_n,
                    dantuo_scheme_count=1,
                )

        return []

    # ============================================================
    # Number Scores
    # ============================================================

    def _run_number_scorer(
        self,
        final_result,
        probability_result,
        fusion_result,
    ):

        scorer = (
            self.number_scorer
        )

        if scorer is None:

            return {
                "front":
                    self._profile_map(
                        probability_result
                    ),

                "back": {},
            }

        for method_name in (
            "score",
            "calculate",
            "predict",
        ):

            method = getattr(
                scorer,
                method_name,
                None
            )

            if not callable(method):
                continue

            try:

                result = method(
                    final_result
                )

                if result is not None:
                    return result

            except TypeError:
                pass

        return {
            "front":
                self._profile_map(
                    probability_result
                ),

            "back": {},
        }

    # ============================================================
    # Final Scorer
    # ============================================================

    def _run_final_scorer(
        self,
        fusion_result,
        probability_result,
        predictor_result,
        features,
    ):

        scorer = (
            self.final_scorer
        )

        if scorer is None:

            return probability_result

        for method_name in (
            "score",
            "calculate",
            "evaluate",
            "predict",
        ):

            method = getattr(
                scorer,
                method_name,
                None
            )

            if not callable(method):
                continue

            try:

                result = method(
                    fusion_result,
                    probability_result,
                )

                if result is not None:
                    return result

            except TypeError:
                pass

        return probability_result


    # ============================================================
    # V5.2.2 Mode Helpers
    # ============================================================

    @staticmethod
    def _mode_sequence(mode):
        """
        返回真正需要执行的投注模式。

        single  -> [single]
        dantuo  -> [dantuo]
        mixed   -> [mixed]
        all     -> [single, dantuo, mixed]

        注意：
        all 不能直接传给 RecommendationEngine。
        V5.2.1 正式运行时 all 被下游退化成 single，
        V5.2.2 在 Pipeline 层显式展开三种模式。
        """
        mode = str(mode).strip().lower()

        if mode == "all":
            # ALL 模式的正式语义：
            #   TOP N = 单式 N + 胆拖 N
            # mixed 只是历史兼容概念，不再额外占用名额。
            return ["single", "dantuo"]

        return [mode]

    @staticmethod
    def _copy_request_for_mode(request, mode):
        """
        创建一个不改变原请求的子模式请求。
        """
        normalized_mode = str(
            mode
        ).strip().lower()

        original_mode = str(
            request.mode
        ).strip().lower()

        betting_plan = (
            request.betting_plan
            if normalized_mode == original_mode
            else None
        )

        return PipelineRequest(
            budget=request.budget,
            append=request.append,
            mode=mode,
            top_n=request.top_n,
            dantuo_config=dict(
                request.dantuo_config or {}
            ),
            nearest_budget=request.nearest_budget,
            history=request.history,
            context=dict(
                request.context or {}
            ),
            metadata=dict(
                request.metadata or {}
            ),
            betting_plan=betting_plan,
        )

    @staticmethod
    def _estimate_recommendation_cost(item, append=False):
        """
        统一估算推荐方案成本。

        优先使用下游已经计算好的 cost / total_cost。
        对普通单式候选按 2/3 元计算。
        对胆拖优先读取 bet_count / combination_count。
        """
        if not isinstance(item, dict):
            return 0.0

        for key in (
            "cost",
            "total_cost",
            "actual_cost",
            "selected_cost",
        ):
            value = item.get(key)
            if value is not None:
                try:
                    return max(float(value), 0.0)
                except (TypeError, ValueError):
                    pass

        candidate = item.get("candidate")
        if isinstance(candidate, dict) and candidate is not item:
            nested = DLTRecommendationPipeline._estimate_recommendation_cost(
                candidate,
                append=append,
            )
            if nested > 0:
                return nested

        mode = str(
            item.get("mode", "single")
        ).strip().lower()

        unit = 3.0 if append else 2.0

        if mode == "dantuo":
            for key in (
                "bet_count",
                "combination_count",
                "notes",
                "count",
            ):
                value = item.get(key)
                if value is not None:
                    try:
                        count = int(value)
                        if count > 0:
                            return count * unit
                    except (TypeError, ValueError):
                        pass

            return unit

        return unit

    @staticmethod
    def _has_dantuo_structure(item):
        """
        判断一个结果是否真的包含胆拖结构。

        不能只看 mode，因为某些旧版 RecommendationEngine
        会收到 mode=dantuo 后仍返回普通 front/back 单式。
        """
        if not isinstance(item, dict):
            return False

        mode = str(
            item.get("mode", "")
        ).strip().lower()

        if mode == "dantuo":
            for key in (
                "dan",
                "tuo",
                "front_dan",
                "front_tuo",
                "front_dan_numbers",
                "front_tuo_numbers",
                "dantuo",
            ):
                if key in item:
                    return True

            candidate = item.get("candidate")
            if isinstance(candidate, dict):
                return DLTRecommendationPipeline._has_dantuo_structure(
                    candidate
                )

            # 某些 BudgetScheme 对象转 dict 后只有 mode/count 等字段。
            # 只要明确存在 bet_count/combination_count，也可以视为胆拖方案。
            if (
                item.get("bet_count") is not None
                or item.get("combination_count") is not None
            ):
                return True

        return False

    @staticmethod
    def _has_mixed_structure(item):
        """
        判断结果是否真正来自 mixed 模式。
        """
        if not isinstance(item, dict):
            return False

        mode = str(
            item.get("mode", "")
        ).strip().lower()

        if mode == "mixed":
            return True

        if "mixed" in item:
            return True

        return False

    def _normalize_mode_result(
        self,
        result,
        mode,
        append=False,
    ):
        """
        给每个子模式结果补齐标准字段。

        不改变 front/back 等业务字段，只增加：
            mode
            append
            cost
        """
        data = self._normalize_recommendations(result)
        output = []

        for raw in data:
            if not isinstance(raw, dict):
                continue

            item = dict(raw)

            # RecommendationEngine 可能把真正方案放在 candidate 中。
            candidate = item.get("candidate")
            if isinstance(candidate, dict):
                merged = dict(candidate)
                merged.update(item)
                item = merged

            item["mode"] = mode
            item["append"] = bool(append)

            cost = self._estimate_recommendation_cost(
                item,
                append=append,
            )
            item["cost"] = cost

            output.append(item)

        return output

    def _build_dantuo_recommendations(
        self,
        candidates,
        request,
        context=None,
    ):
        """
        V5.3.3 胆拖推荐：多样化胆码 + 组合结构评分。

        当 request 来自 BettingPlan 时，用户已经锁定：
            front_dan_count
            front_tuo_count
            back_dan_count
            back_tuo_count
            append

        Pipeline 不允许把用户选择的方案重新改成其他结构。

        推荐策略：
            1. 从完整候选池取得模型评分种子；
            2. 根据 request.dantuo_config 确定目标结构；
            3. 从候选池 + 模型融合分中构造足够号码；
            4. 按模型评分排序后切分胆/拖；
            5. 用官方规则核验注数与金额；
            6. 去重并输出 TOP N。

        说明：
            这里不随机生成号码，号码来源仍然是模型候选/融合评分。
            Calculator 负责“方案多少钱”，本函数负责“方案里选哪些号码”。
        """

        if not candidates:
            return []

        target = max(
            int(request.top_n),
            1,
        )

        # --------------------------------------------------------
        # 读取已经锁定的胆拖结构。
        #
        # Legacy request 没有 dantuo_config 时仍使用原默认：
        #   1+4 / 0+2
        # 以保持旧接口兼容。
        # --------------------------------------------------------

        config = dict(
            request.dantuo_config or {}
        )

        front_dan_count = int(
            config.get(
                "front_dan_count",
                1,
            )
        )

        front_tuo_count = int(
            config.get(
                "front_tuo_count",
                4,
            )
        )

        back_dan_count = int(
            config.get(
                "back_dan_count",
                0,
            )
        )

        back_tuo_count = int(
            config.get(
                "back_tuo_count",
                2,
            )
        )

        # --------------------------------------------------------
        # 请求结构必须合法。
        # 正式 V5.3 已经在 BettingPlan 层校验过。
        # Legacy request 则再次使用官方规则校验。
        # --------------------------------------------------------

        try:
            DLTOfficialRules.validate_dantuo_counts(
                front_dan_count,
                front_tuo_count,
                back_dan_count,
                back_tuo_count,
            )
        except (
            TypeError,
            ValueError,
        ):
            return []

        # --------------------------------------------------------
        # 候选级评分种子
        # --------------------------------------------------------

        seed_count = max(
            target * 5,
            20,
        )

        seed_source = (
            self._normalize_recommendations(
                candidates
            )
        )

        try:
            seed_request = (
                self._copy_request_for_mode(
                    request,
                    "single",
                )
            )

            # 子请求只是用于取得候选级评分。
            # 不携带锁定的 dantuo BettingPlan，
            # 防止子请求的 mode=single 与 dantuo 方案发生混淆。
            seed_request.betting_plan = None
            seed_request.dantuo_config = None
            seed_request.top_n = seed_count

            # 重要：种子候选只是为最终胆拖方案提供号码组合，
            # 不代表用户要购买这些单式票。因此不能继承最终胆拖的
            # 20/30 元方案金额，否则会把内部种子数限制在约 10 注。
            seed_unit_price = 3.0 if request.append else 2.0
            seed_request.budget = float(seed_count) * seed_unit_price
            seed_request.nearest_budget = False

            scored = (
                self._run_recommendation_engine(
                    seed_source,
                    seed_request,
                    context=context,
                )
            )

        except Exception:
            scored = []

        if not scored:
            scored = (
                self._sort_and_limit(
                    seed_source,
                    seed_count,
                )
            )

        # 将推荐引擎给出的种子与原始候选池合并。
        # 如果预算优化/单式推荐器只返回少量候选，继续从原始候选池补足，
        # 避免后续胆拖方案去重后无法达到 TOP N。
        scored = self._normalize_recommendations(scored)
        seed_pool_limit = max(
            seed_count * 5,
            target * 20,
        )

        def seed_signature(item):
            if not isinstance(item, dict):
                return None

            front_values = (
                item.get("front")
                or item.get("front_numbers")
                or []
            )
            back_values = (
                item.get("back")
                or item.get("back_numbers")
                or []
            )

            try:
                front_key = tuple(sorted({int(x) for x in front_values}))
                back_key = tuple(sorted({int(x) for x in back_values}))
            except (TypeError, ValueError):
                return None

            if not front_key or not back_key:
                return None

            return front_key, back_key

        expanded_seeds = []
        seen_seed_signatures = set()

        for seed_item in list(scored) + list(seed_source):
            signature = seed_signature(seed_item)
            if signature is None or signature in seen_seed_signatures:
                continue

            seen_seed_signatures.add(signature)
            expanded_seeds.append(seed_item)

            if len(expanded_seeds) >= seed_pool_limit:
                break

        scored = expanded_seeds

        # --------------------------------------------------------
        # Model Fusion 号码评分
        # --------------------------------------------------------

        fusion = {}

        if isinstance(
            context,
            dict,
        ):
            fusion = (
                context.get("fusion")
                or {}
            )

        if not isinstance(
            fusion,
            dict,
        ):
            fusion = {}

        front_scores = (
            fusion.get("front")
            or {}
        )

        back_scores = (
            fusion.get("back")
            or {}
        )

        def number_score(
            score_map,
            number,
        ):
            if not isinstance(
                score_map,
                dict,
            ):
                return 0.0

            value = score_map.get(
                number,
                score_map.get(
                    str(number),
                    0.0,
                ),
            )

            try:
                if isinstance(
                    value,
                    dict,
                ):
                    value = value.get(
                        "score",
                        value.get(
                            "probability",
                            value.get(
                                "value",
                                0.0,
                            ),
                        ),
                    )

                return float(value)

            except (
                TypeError,
                ValueError,
            ):
                return 0.0

        def ranked_numbers(
            score_map,
            minimum_value,
            maximum_value,
        ):
            values = []

            if isinstance(
                score_map,
                dict,
            ):
                for key in score_map:
                    try:
                        number = int(key)
                    except (
                        TypeError,
                        ValueError,
                    ):
                        continue

                    if not (
                        minimum_value
                        <= number
                        <= maximum_value
                    ):
                        continue

                    values.append(
                        (
                            number,
                            number_score(
                                score_map,
                                number,
                            ),
                        )
                    )

            values.sort(
                key=lambda item: (
                    -item[1],
                    item[0],
                )
            )

            return [
                number
                for number, _ in values
            ]

        def score_dantuo_structure(front_dan_numbers, front_tuo_numbers):
            """对该胆拖方案实际覆盖的前区 5 号码组合进行结构评分。

            返回的只是真正调用成功的结构模型明细；没有相应评分方法时不伪造分数。
            为控制计算开销，最多确定性评估 64 个实际前区组合。
            """
            predictor = getattr(self, "predictor", None)
            models = getattr(predictor, "models", {})
            if not isinstance(models, dict):
                models = {}

            try:
                fixed_dan = sorted({int(x) for x in front_dan_numbers})
                moving_tuo = sorted({int(x) for x in front_tuo_numbers})
            except (TypeError, ValueError):
                return {}, 0

            choose_count = 5 - len(fixed_dan)
            if choose_count < 0 or choose_count > len(moving_tuo):
                return {}, 0

            component_values = {
                "sum": [],
                "interval": [],
                "consecutive": [],
                "distribution": [],
            }
            checked = 0

            for chosen_tuo in islice(combinations(moving_tuo, choose_count), 64):
                ticket_front = sorted(fixed_dan + list(chosen_tuo))
                if len(ticket_front) != 5 or len(set(ticket_front)) != 5:
                    continue
                checked += 1

                # Sum 模型：按该实际 5 号码组合的和值评分。
                model = models.get("sum")
                method = getattr(model, "score_sum", None)
                if callable(method):
                    try:
                        value = float(method(sum(ticket_front)))
                        if value == value and value not in (float("inf"), float("-inf")):
                            component_values["sum"].append(max(0.0, min(100.0, value)))
                    except (TypeError, ValueError, ArithmeticError):
                        pass

                # Interval 模型：沿用 FeaturePipeline 定义的三区：1-12、13-24、25-35。
                model = models.get("interval")
                method = getattr(model, "score_structure", None)
                if callable(method):
                    counts = [
                        sum(1 for number in ticket_front if 1 <= number <= 12),
                        sum(1 for number in ticket_front if 13 <= number <= 24),
                        sum(1 for number in ticket_front if 25 <= number <= 35),
                    ]
                    try:
                        value = float(method("-".join(str(x) for x in counts)))
                        if value == value and value not in (float("inf"), float("-inf")):
                            component_values["interval"].append(max(0.0, min(100.0, value)))
                    except (TypeError, ValueError, ArithmeticError):
                        pass

                # Consecutive 模型：根据该实际组合计算连号组。
                model = models.get("consecutive")
                method = getattr(model, "score_consecutive", None)
                if callable(method):
                    groups = []
                    current = []
                    for number in ticket_front:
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
                        "has_two": any(length >= 2 for length in lengths),
                        "has_three": any(length >= 3 for length in lengths),
                    }
                    try:
                        value = float(method(feature))
                        if value == value and value not in (float("inf"), float("-inf")):
                            component_values["consecutive"].append(max(0.0, min(100.0, value)))
                    except (TypeError, ValueError, ArithmeticError):
                        pass

                # Distribution 模型：使用其明确的奇偶结构接口（如实现了该接口）。
                model = models.get("distribution")
                method = getattr(model, "score_odd_even", None)
                if callable(method):
                    odd_count = sum(1 for number in ticket_front if number % 2 == 1)
                    even_count = 5 - odd_count
                    try:
                        value = float(method(odd_count, even_count))
                        if value == value and value not in (float("inf"), float("-inf")):
                            component_values["distribution"].append(max(0.0, min(100.0, value)))
                    except (TypeError, ValueError, ArithmeticError):
                        pass

            details = {}
            for model_name, values in component_values.items():
                if not values:
                    continue
                details[model_name] = {
                    "mean_score": round(sum(values) / len(values), 6),
                    "ticket_combinations_scored": len(values),
                    "method": {
                        "sum": "score_sum",
                        "interval": "score_structure",
                        "consecutive": "score_consecutive",
                        "distribution": "score_odd_even",
                    }[model_name],
                }

            return details, checked

        def choose_diverse_dan(pool, count, previous_groups, score_map):
            """在高分候选中优先选择与已入选胆码交集较小的新组合。"""
            if count <= 0:
                return []

            options = combinations(pool, count)
            best_group = None
            best_key = None
            previous_sets = [set(group) for group in previous_groups]

            for option in options:
                group = tuple(sorted(option))
                overlaps = [len(set(group) & old) for old in previous_sets]
                group_score = sum(number_score(score_map, number) for number in group)
                key = (
                    max(overlaps, default=0),
                    sum(overlaps),
                    -group_score,
                    group,
                )
                if best_key is None or key < best_key:
                    best_key = key
                    best_group = group

            return list(best_group) if best_group is not None else []

        def build_model_score_breakdown(
            selected_front_numbers,
            scheme_score,
            selected_fusion_scores,
        ):
            """返回真实使用的逐模型前区分，以及融合/后区基准分。"""
            predictions = (
                context.get("predictions", {})
                if isinstance(context, dict)
                else {}
            )
            model_weights = (
                context.get("weights", {})
                if isinstance(context, dict)
                else {}
            )

            if not isinstance(predictions, dict):
                predictions = {}
            if not isinstance(model_weights, dict):
                model_weights = {}

            fusion_metadata = fusion.get("metadata", {})
            effective = (
                fusion_metadata.get("effective_models", [])
                if isinstance(fusion_metadata, dict)
                else []
            )
            effective = {
                str(name).strip().lower()
                for name in effective
            }

            details = {}
            for model_name, model_result in predictions.items():
                normalized_name = str(model_name).strip().lower()
                if effective and normalized_name not in effective:
                    continue

                raw_scores = self._extract_number_score_map(
                    model_result
                )
                if not raw_scores:
                    continue

                normalized_scores = self._normalize_number_scores(
                    raw_scores
                )
                selected_scores = {
                    str(number): round(
                        float(normalized_scores[number]), 6
                    )
                    for number in selected_front_numbers
                    if number in normalized_scores
                }
                if not selected_scores:
                    continue

                try:
                    weight = float(
                        model_weights.get(
                            normalized_name,
                            model_weights.get(model_name, 0.0),
                        )
                    )
                except (TypeError, ValueError):
                    weight = 0.0

                details[str(model_name)] = {
                    "weight": round(weight, 8),
                    "selected_front_scores": selected_scores,
                    "front_mean_score": round(
                        sum(selected_scores.values()) / len(selected_scores),
                        6,
                    ),
                }

            back_selected_scores = (
                dict(selected_fusion_scores.get("back_dan", {}))
                | dict(selected_fusion_scores.get("back_tuo", {}))
            )
            front_selected_scores = (
                dict(selected_fusion_scores.get("front_dan", {}))
                | dict(selected_fusion_scores.get("front_tuo", {}))
            )

            details["_fusion_summary"] = {
                "scheme_score": round(float(scheme_score), 6),
                "front_mean_score": round(
                    sum(front_selected_scores.values())
                    / len(front_selected_scores),
                    6,
                ) if front_selected_scores else 0.0,
                "back_mean_score": round(
                    sum(back_selected_scores.values())
                    / len(back_selected_scores),
                    6,
                ) if back_selected_scores else 0.0,
            }

            # 当前 Pipeline 的后区融合分是历史频率平滑基准，
            # 不是独立后区模型的评分，因此单独标明来源。
            details["_back_frequency_baseline"] = {
                "source": "smoothed_historical_frequency",
                "selected_scores": back_selected_scores,
            }

            return details

        front_rank = ranked_numbers(
            front_scores,
            1,
            35,
        )

        back_rank = ranked_numbers(
            back_scores,
            1,
            12,
        )

        results = []
        seen = set()
        selected_front_dan_groups = []
        selected_back_dan_groups = []

        # --------------------------------------------------------
        # 逐个 seed 构造一个独立胆拖方案。
        # 胆码组合跨 seed 做多样性选择，避免 TOP N 全部复制相同胆码。
        # --------------------------------------------------------

        for seed_index, seed in enumerate(scored):

            if not isinstance(
                seed,
                dict,
            ):
                continue

            front = (
                seed.get("front")
                or seed.get(
                    "front_numbers"
                )
                or []
            )

            back = (
                seed.get("back")
                or seed.get(
                    "back_numbers"
                )
                or []
            )

            try:
                front = sorted(
                    {
                        int(x)
                        for x in front
                    }
                )

                back = sorted(
                    {
                        int(x)
                        for x in back
                    }
                )

            except (
                TypeError,
                ValueError,
            ):
                continue

            if not all(
                1 <= x <= 35
                for x in front
            ):
                continue

            if not all(
                1 <= x <= 12
                for x in back
            ):
                continue

            # ----------------------------------------------------
            # 前区候选池
            # ----------------------------------------------------

            front_required = (
                front_dan_count
                + front_tuo_count
            )

            front_pool = []

            for number in front:
                if number not in front_pool:
                    front_pool.append(number)

            # 旧逻辑只补足 front_required 个号码，随后每次都取最高分的前几个作胆码。
            # 现在为胆码选择保留更宽的高分号码池，以便在高分与组合多样性间平衡。
            front_pool_target = front_required
            if front_dan_count > 0:
                front_pool_target = min(
                    35,
                    max(
                        front_required + min(target, 10),
                        front_required + 8,
                    ),
                )

            for number in front_rank:
                if number not in front_pool:
                    front_pool.append(number)

                if len(front_pool) >= front_pool_target:
                    break

            if len(front_pool) < front_required:
                continue

            front_pool.sort(
                key=lambda number: (
                    -number_score(front_scores, number),
                    number,
                )
            )

            if front_dan_count > 0:
                dan_pool_size = min(
                    len(front_pool),
                    max(
                        front_required + min(target, 10),
                        front_dan_count + 5,
                    ),
                )
                front_dan = choose_diverse_dan(
                    front_pool[:dan_pool_size],
                    front_dan_count,
                    selected_front_dan_groups,
                    front_scores,
                )
            else:
                front_dan = []

            if len(front_dan) != front_dan_count:
                continue

            front_dan_set = set(front_dan)
            front_tuo_ranked = [
                number for number in front_pool
                if number not in front_dan_set
            ]
            front_tuo = sorted(front_tuo_ranked[:front_tuo_count])

            if (
                len(front_dan) != front_dan_count
                or len(front_tuo) != front_tuo_count
            ):
                continue

            # ----------------------------------------------------
            # 后区候选池
            # ----------------------------------------------------

            back_required = (
                back_dan_count
                + back_tuo_count
            )

            back_pool = []

            for number in back:
                if number not in back_pool:
                    back_pool.append(number)

            back_pool_target = back_required
            if back_dan_count > 0:
                back_pool_target = min(
                    12,
                    max(
                        back_required + min(target, 5),
                        back_required + 3,
                    ),
                )

            for number in back_rank:
                if number not in back_pool:
                    back_pool.append(number)

                if len(back_pool) >= back_pool_target:
                    break

            if len(back_pool) < back_required:
                continue

            back_pool.sort(
                key=lambda number: (
                    -number_score(back_scores, number),
                    number,
                )
            )

            if back_dan_count > 0:
                back_dan_pool_size = min(
                    len(back_pool),
                    max(back_required + min(target, 5), back_dan_count + 2),
                )
                back_dan = choose_diverse_dan(
                    back_pool[:back_dan_pool_size],
                    back_dan_count,
                    selected_back_dan_groups,
                    back_scores,
                )
            else:
                back_dan = []

            if len(back_dan) != back_dan_count:
                continue

            back_dan_set = set(back_dan)
            back_tuo_ranked = [
                number for number in back_pool
                if number not in back_dan_set
            ]
            back_tuo = sorted(back_tuo_ranked[:back_tuo_count])

            if (
                len(back_dan) != back_dan_count
                or len(back_tuo) != back_tuo_count
            ):
                continue

            # ----------------------------------------------------
            # 去重
            # ----------------------------------------------------

            key = (
                tuple(front_dan),
                tuple(front_tuo),
                tuple(back_dan),
                tuple(back_tuo),
            )

            if key in seen:
                continue

            seen.add(key)

            # ----------------------------------------------------
            # 官方规则最终核验
            # ----------------------------------------------------

            try:
                official = (
                    DLTOfficialRules.calculate_dantuo(
                        front_dan=front_dan,
                        front_tuo=front_tuo,
                        back_dan=back_dan,
                        back_tuo=back_tuo,
                        append=request.append,
                    )
                )

            except (
                TypeError,
                ValueError,
            ):
                continue

            combination_count = int(
                getattr(
                    official,
                    "combination_count",
                    0,
                )
            )

            total_cost = float(
                getattr(
                    official,
                    "total_cost",
                    0.0,
                )
            )

            unit_price = float(
                getattr(
                    official,
                    "price_per_bet",
                    (
                        3.0
                        if request.append
                        else 2.0
                    ),
                )
            )

            if (
                combination_count <= 0
                or total_cost <= 0
            ):
                continue

            # V5.3 锁定方案的实际金额必须落在请求的计算金额以内。
            if request.budget is not None:
                try:
                    request_budget = float(
                        request.budget
                    )
                except (
                    TypeError,
                    ValueError,
                ):
                    request_budget = 0.0

                if (
                    total_cost
                    > request_budget
                ):
                    continue

            # 最终胆拖方案的分数应来自实际选中的号码融合分，
            # 不能直接照搬普通单式种子的 score（该字段可能为 0）。
            fusion_scores = {
                "front_dan": {
                    str(number): round(
                        number_score(front_scores, number), 6
                    )
                    for number in front_dan
                },
                "front_tuo": {
                    str(number): round(
                        number_score(front_scores, number), 6
                    )
                    for number in front_tuo
                },
                "back_dan": {
                    str(number): round(
                        number_score(back_scores, number), 6
                    )
                    for number in back_dan
                },
                "back_tuo": {
                    str(number): round(
                        number_score(back_scores, number), 6
                    )
                    for number in back_tuo
                },
            }

            selected_fusion_values = (
                list(fusion_scores["front_dan"].values())
                + list(fusion_scores["front_tuo"].values())
                + list(fusion_scores["back_dan"].values())
                + list(fusion_scores["back_tuo"].values())
            )

            if (
                selected_fusion_values
                and (front_scores or back_scores)
            ):
                score = sum(selected_fusion_values) / len(
                    selected_fusion_values
                )
            else:
                score = None
                for score_key in (
                    "final_score",
                    "score",
                    "total_score",
                    "strategy_score",
                ):
                    raw_score = seed.get(score_key)
                    if raw_score is None:
                        continue
                    try:
                        score = float(raw_score)
                        break
                    except (TypeError, ValueError):
                        continue

                if score is None:
                    score = 0.0

            number_fusion_score = round(float(score), 6)

            structure_model_scores, scored_ticket_count = score_dantuo_structure(
                front_dan,
                front_tuo,
            )
            structure_means = [
                value["mean_score"]
                for value in structure_model_scores.values()
                if isinstance(value, dict) and value.get("mean_score") is not None
            ]
            structure_score = (
                round(sum(structure_means) / len(structure_means), 6)
                if structure_means
                else None
            )

            # 结构模型只在有真实评分时参与；不把 candidate_stage 标记当作评分。
            # 固定比例使 number fusion 保持主导，结构模型用于候选方案排序的次级修正。
            if structure_score is not None:
                score = round(
                    number_fusion_score * 0.80 + structure_score * 0.20,
                    6,
                )
            else:
                score = number_fusion_score

            seed_model_scores = build_model_score_breakdown(
                front_dan + front_tuo,
                score,
                fusion_scores,
            )
            if structure_model_scores:
                seed_model_scores["_scheme_structure_scores"] = structure_model_scores
            seed_model_scores["_score_components"] = {
                "number_fusion_score": number_fusion_score,
                "structure_score": structure_score,
                "final_score": score,
                "weights": {
                    "number_fusion": 0.80 if structure_score is not None else 1.0,
                    "structure": 0.20 if structure_score is not None else 0.0,
                },
                "ticket_combinations_scored": scored_ticket_count,
                "semantics": "heuristic ranking score; not a probability",
            }

            # 若种子自身包含逐模型评分，则保留原始结果，避免丢失下游已有信息。
            raw_seed_model_scores = seed.get("model_scores")
            if isinstance(raw_seed_model_scores, dict) and raw_seed_model_scores:
                seed_model_scores["_seed_model_scores"] = raw_seed_model_scores

            locked_plan = (
                getattr(
                    request,
                    "betting_plan",
                    None,
                )
                is not None
            )

            results.append(
                {
                    "mode": "dantuo",

                    "front_dan":
                        front_dan,

                    "front_tuo":
                        front_tuo,

                    "back_dan":
                        back_dan,

                    "back_tuo":
                        back_tuo,

                    "append":
                        bool(request.append),

                    "combination_count":
                        combination_count,

                    "cost":
                        total_cost,

                    "plan_total_cost":
                        total_cost,

                    "unit_price":
                        unit_price,

                    "score":
                        score,

                    "final_score":
                        score,

                    # model_scores 保留种子中的原始逐模型评分；
                    # fusion_scores 则明确记录最终入选号码的融合分，
                    # 不把融合分伪装成单个模型的明细分。
                    "model_scores":
                        seed_model_scores,

                    "fusion_scores":
                        fusion_scores,

                    "metadata": {
                        "type":
                            "dantuo",

                        "source":
                            (
                                "V5.3.3_locked_betting_plan"
                                if locked_plan
                                else
                                "V5.3.3_legacy_dantuo"
                            ),

                        "locked":
                            locked_plan,

                        "front_dan_count":
                            front_dan_count,

                        "front_tuo_count":
                            front_tuo_count,

                        "back_dan_count":
                            back_dan_count,

                        "back_tuo_count":
                            back_tuo_count,

                        "seed_front":
                            front,

                        "seed_back":
                            back,
                    },
                }
            )

            if front_dan_count > 0:
                selected_front_dan_groups.append(tuple(sorted(front_dan)))
            if back_dan_count > 0:
                selected_back_dan_groups.append(tuple(sorted(back_dan)))

            if len(results) >= target:
                break

        return self._sort_and_limit(
            results,
            target,
        )

    def _run_one_mode(
        self,
        candidates,
        request,
        context=None,
    ):
        """
        执行一个真实投注模式。

        这里仍然复用现有 BudgetOptimizer /
        RecommendationEngine，因此不会破坏 V5.2.1 的
        依赖注入接口。
        """
        # V5.3.2：胆拖必须先形成真正的胆拖结构，
        # 不能把普通 5+2 候选经过预算优化后直接当作胆拖。
        if str(request.mode).strip().lower() == "dantuo":
            mode_candidates = list(candidates or [])
            recommendations = self._build_dantuo_recommendations(
                mode_candidates,
                request,
                context=context,
            )
        else:
            if str(request.mode).strip().lower() == "single":
                # 单式候选集直接进入推荐引擎；预算不得先行淘汰候选。
                # ?????????????????????
                mode_candidates = self._deduplicate_single_tickets(
                    self._normalize_recommendations(candidates)
                )
            else:
                mode_candidates = self._run_budget_optimizer(
                    candidates,
                    request,
                )

            recommendations = self._run_recommendation_engine(
                mode_candidates,
                request,
                context=context,
            )

            recommendations = self._normalize_mode_result(
                recommendations,
                mode=request.mode,
                append=request.append,
            )

            # ?????????????????????
            if str(request.mode).strip().lower() == "single":
                recommendations = self._deduplicate_single_tickets(
                    recommendations
                )

        # --------------------------------------------------------
        # 模式真实性校验
        # --------------------------------------------------------
        # 某些旧版 RecommendationEngine 会忽略 mode 参数，
        # 例如收到 mode="dantuo" 仍返回普通 5+2 单式。
        # V5.2.2 不能把这种结果伪装成胆拖/混合。
        if request.mode == "dantuo":
            recommendations = [
                item
                for item in recommendations
                if self._has_dantuo_structure(item)
            ]

        elif request.mode == "mixed":
            recommendations = [
                item
                for item in recommendations
                if self._has_mixed_structure(item)
            ]

        # 单式不按预算删除推荐；预算仅用于金额展示。
        # 胆拖/混合暂时保留原有预算安全边界。
        try:
            budget = float(request.budget)
        except (TypeError, ValueError):
            budget = 0.0

        filtered = []
        for item in recommendations:
            cost = self._estimate_recommendation_cost(
                item,
                append=request.append,
            )

            if isinstance(item, dict):
                item["cost"] = cost

            if (
                str(request.mode).strip().lower() == "single"
                or cost <= budget
            ):
                filtered.append(item)

        return {
            "mode": request.mode,
            "optimized": mode_candidates,
            "recommendations": filtered,
        }

    def _run_all_modes(
        self,
        candidates,
        request,
        context=None,
    ):
        """
        V5.2.2 ALL 模式：

            single
            dantuo
            mixed

        三条推荐链路独立运行，最后统一评分/去重/TOP N。

        如果某个旧组件不支持某模式，该模式返回空列表，
        不影响另外两个模式。
        """
        mode_results = {}

        all_recommendations = []

        for mode in self._mode_sequence("all"):
            sub_request = self._copy_request_for_mode(
                request,
                mode,
            )

            sub_context = dict(context or {})
            sub_context.update({
                "requested_mode": "all",
                "active_mode": mode,
                "mode_pipeline": True,
            })

            try:
                result = self._run_one_mode(
                    candidates,
                    sub_request,
                    context=sub_context,
                )
            except Exception as exc:
                result = {
                    "mode": mode,
                    "optimized": [],
                    "recommendations": [],
                    "error": str(exc),
                }

            mode_results[mode] = result

            for item in result.get(
                "recommendations",
                [],
            ):
                if isinstance(item, dict):
                    all_recommendations.append(item)

        # --------------------------------------------------------
        # 去重
        # --------------------------------------------------------
        unique = []
        seen = set()

        for item in all_recommendations:
            candidate = item.get("candidate")

            if isinstance(candidate, dict):
                identity_source = candidate
            else:
                identity_source = item

            front = identity_source.get(
                "front",
                identity_source.get(
                    "front_numbers",
                    [],
                ),
            )
            back = identity_source.get(
                "back",
                identity_source.get(
                    "back_numbers",
                    [],
                ),
            )

            try:
                front_key = tuple(
                    sorted(
                        int(x)
                        for x in front
                    )
                )
            except (TypeError, ValueError):
                front_key = tuple()

            try:
                back_key = tuple(
                    sorted(
                        int(x)
                        for x in back
                    )
                )
            except (TypeError, ValueError):
                back_key = tuple()

            # 胆拖必须保留 dan/tuo 结构，
            # 因此不能和同号码的单式简单视为同一方案。
            if item.get("mode") == "dantuo":
                dan = (
                    item.get("dan")
                    or item.get("front_dan")
                    or item.get("front_dan_numbers")
                    or []
                )
                tuo = (
                    item.get("tuo")
                    or item.get("front_tuo")
                    or item.get("front_tuo_numbers")
                    or []
                )

                try:
                    structure_key = (
                        "dantuo",
                        tuple(sorted(int(x) for x in dan)),
                        tuple(sorted(int(x) for x in tuo)),
                        back_key,
                    )
                except (TypeError, ValueError):
                    structure_key = (
                        "dantuo",
                        front_key,
                        back_key,
                    )
            else:
                structure_key = (
                    item.get("mode", "single"),
                    front_key,
                    back_key,
                )

            if structure_key in seen:
                continue

            seen.add(structure_key)
            unique.append(item)

        ranked = self._sort_and_limit(
            unique,
            request.top_n,
        )

        mode_counts = {
            mode: len(
                mode_results.get(
                    mode,
                    {},
                ).get(
                    "recommendations",
                    [],
                )
            )
            for mode in (
                "single",
                "dantuo",
                "mixed",
            )
        }

        mode_candidate_counts = {
            mode: self._safe_len(
                mode_results.get(
                    mode,
                    {},
                ).get(
                    "optimized",
                    [],
                )
            )
            for mode in (
                "single",
                "dantuo",
                "mixed",
            )
        }

        return {
            "recommendations": ranked,
            "mode_results": mode_results,
            "mode_counts": mode_counts,
            "mode_candidate_counts": mode_candidate_counts,
            "candidate_count": sum(
                mode_candidate_counts.values()
            ),
        }

    # ============================================================
    # Full Run
    # ============================================================

    def run(
        self,
        request=None,
        history=None,
        budget=20,
        append=False,
        mode="single",
        top_n=10,
        candidate_count=10000,
    ) -> PipelineResult:
        """
        V5.2.2 Pipeline 主入口。

        兼容：
            pipeline.run(PipelineRequest(...))
            pipeline.run(history, budget=20)

        核心变化：
            mode=all 不再直接交给下游。
            Pipeline 会显式执行：
                single
                dantuo
                mixed

            三种结果统一去重、排序并截取 TOP N。
        """

        if isinstance(request, PipelineRequest):
            pipeline_request = request

        elif request is not None and history is None:
            history = request
            pipeline_request = PipelineRequest(
                budget=budget,
                append=append,
                mode=mode,
                top_n=top_n,
                history=history,
            )

        else:
            pipeline_request = PipelineRequest(
                budget=budget,
                append=append,
                mode=mode,
                top_n=top_n,
                history=history,
            )

        errors = []

        try:
            # ====================================================
            # V5.3：先解析 BettingPlan
            # ====================================================

            pipeline_request = (
                self._prepare_betting_plan_request(
                    pipeline_request
                )
            )

            pipeline_request.mode = self._normalize_mode(
                pipeline_request.mode
            )

            # ====================================================
             # 先校验原始请求，防止非法预算被后续自动计算覆盖。
            # 单式 budget=None 合法；
            # 明确传入 0、负数或非数字预算则必须被拦截。
            # ====================================================
            self._validate_request(
                pipeline_request
            )

            # ====================================================
            # 单式内部费用计算
            # 预算不决定推荐数量，仅根据注数和追加状态计算费用。
            # ====================================================
            if (
                pipeline_request.mode == "single"
                and pipeline_request.betting_plan is None
            ):
                requested_count = int(pipeline_request.top_n)

                unit_price = (
                    3.0 if pipeline_request.append else 2.0
                )

                pipeline_request.budget = (
                    requested_count * unit_price
               )

            if history is None:
                history = pipeline_request.history

            if history is None:
                history = load_history(500)

            pipeline_request.history = history

            # ====================================================
            # 1. Model Registry
            # ====================================================

            models = self.load_model_registry()

            # ====================================================
            # 2. Features
            # ====================================================

            features = self._build_features(
                history
            )

            # ====================================================
            # 3. Predictor
            # ====================================================

            predictor_result = self._run_predictor(
                features,
                history,
            )

            self.last_predictions = predictor_result

            # ====================================================
            # 4. Adaptive Weight
            # ====================================================

            try:
                number_weight_model_names = self._get_number_weight_model_names(
                    predictor_result
                )
                if number_weight_model_names:
                    weights = self.calculate_adaptive_weights(
                        model_names=number_weight_model_names
                    )
                else:
                    # ??????????????/????????
                    weights = self.calculate_adaptive_weights()
            except Exception:
                weights = {}

            # ====================================================
            # 5. Model Fusion
            # ====================================================

            if weights and self.model_fusion_engine is not None:
                try:
                    self.model_fusion_engine.model_weights = {
                        str(k).strip().lower(): float(v)
                        for k, v in weights.items()
                    }
                except Exception:
                    pass

            fusion_context = {
                "pipeline_version": self.VERSION,
                "models": models,
                "features": features,
                "predictions": predictor_result,
                "weights": weights,
                "history": history,
                "requested_mode": pipeline_request.mode,
                **(pipeline_request.context or {}),
            }

            fusion_result = self._run_model_fusion(
                predictor_result,
                features,
                weights=weights,
                context=fusion_context,
            )

            # ====================================================
            # 6. Probability
            # ====================================================

            probability_result = self._run_probability(
                fusion_result,
                predictor_result,
                features,
            )

            # ====================================================
            # 7. Candidate Generator
            # ====================================================

            self.prepare_candidate_generator(
                history
            )

            candidates = self.generate_candidates(
                fusion_result,
                probability_result,
                count=candidate_count,
            )

            if candidates is None:
                candidates = []

            self.last_candidates = candidates

            # ====================================================
            # 8. Common Context
            # ====================================================

            context = {
                "pipeline_version": self.VERSION,
                "models": models,
                "features": features,
                "predictions": predictor_result,
                "weights": weights,
                "fusion": fusion_result,
                "probability": probability_result,
                "history": history,
                "budget": pipeline_request.budget,
                "append": pipeline_request.append,
                "requested_mode": pipeline_request.mode,
                **(pipeline_request.context or {}),
            }

            self.last_context = context

            # ====================================================
            # 9~11. Mode-specific Recommendation
            # ====================================================

            if pipeline_request.mode == "all":
                all_result = self._run_all_modes(
                    candidates,
                    pipeline_request,
                    context=context,
                )

                recommendations = all_result[
                    "recommendations"
                ]

                mode_results = all_result[
                    "mode_results"
                ]

                mode_counts = all_result[
                    "mode_counts"
                ]

                mode_candidate_counts = all_result[
                    "mode_candidate_counts"
                ]

                effective_candidate_count = (
                    all_result[
                        "candidate_count"
                    ]
                )

            else:
                single_result = self._run_one_mode(
                    candidates,
                    pipeline_request,
                    context=context,
                )

                recommendations = self._sort_and_limit(
                    single_result[
                        "recommendations"
                    ],
                    pipeline_request.top_n,
                )

                mode_results = {
                    pipeline_request.mode:
                        single_result,
                }

                mode_counts = {
                    "single": 0,
                    "dantuo": 0,
                    "mixed": 0,
                }

                mode_counts[
                    pipeline_request.mode
                ] = len(recommendations)

                mode_candidate_counts = {
                    "single": 0,
                    "dantuo": 0,
                    "mixed": 0,
                }

                mode_candidate_counts[
                    pipeline_request.mode
                ] = self._safe_len(
                    single_result[
                        "optimized"
                    ]
                )

                effective_candidate_count = (
                    self._safe_len(
                        candidates
                    )
                )

            self.last_recommendations = (
                recommendations
            )

            # ====================================================
            # 12. Validator
            # ====================================================

            validated = self.validate(
                {
                    "budget": pipeline_request.budget,
                    "append": pipeline_request.append,
                    "mode": pipeline_request.mode,
                    "recommendations": recommendations,
                    "recommendation_count": len(
                        recommendations
                    ),
                },
                budget=pipeline_request.budget,
            )

            self.last_validated = validated

            # ====================================================
            # Cost summary
            # ====================================================

            total_recommendation_cost = sum(
                self._estimate_recommendation_cost(
                    item,
                    append=pipeline_request.append,
                )
                for item in recommendations
            )

            nearest_budget = (
                self._find_nearest_budget(
                    validated,
                    pipeline_request.budget,
                )
            )

            if nearest_budget is None:
                nearest_budget = (
                    total_recommendation_cost
                    if total_recommendation_cost > 0
                    else None
                )

            # ====================================================
            # V5.2.3 Signal Diagnostics
            # ====================================================
            signal_diagnostics = {
                "feature_keys": sorted(features.keys()) if isinstance(features, dict) else [],
                "prediction_model_count": len(predictor_result) if isinstance(predictor_result, dict) else 0,
                "fusion_front_count": self._safe_len(fusion_result.get("front", {})) if isinstance(fusion_result, dict) else 0,
                "fusion_back_count": self._safe_len(fusion_result.get("back", {})) if isinstance(fusion_result, dict) else 0,
                "probability_front_count": self._safe_len(probability_result.get("front", [])) if isinstance(probability_result, dict) else 0,
                "probability_back_count": self._safe_len(probability_result.get("back", [])) if isinstance(probability_result, dict) else 0,
                "fusion_source": (fusion_result.get("metadata", {}).get("source") if isinstance(fusion_result, dict) else None),
            }

            # ====================================================
            # Metadata
            # ====================================================

            # ALL 模式预算口径：
            # 单式与胆拖分别在同一 budget 下各自生成 TOP N。
            # 因而 ALL 的总金额可以达到 2 * budget；
            # 这里显式记录预算范围，避免把两套预算误认为一套。
            cost_by_mode = {}
            for mode_name in ("single", "dantuo", "mixed"):
                mode_items = mode_results.get(mode_name, {}).get("recommendations", [])
                if mode_items:
                    cost_by_mode[mode_name] = round(sum(
                        self._estimate_recommendation_cost(
                            item,
                            append=pipeline_request.append,
                        )
                        for item in mode_items
                    ), 6)

            metadata = {
                "signal_diagnostics": signal_diagnostics,
                "version": (
                    dict(self.version_info)
                    if self.version_info
                    else {
                        "system": "DLT-LAB V5.2",
                        "pipeline": self.VERSION,
                    }
                ),

                "pipeline_version": self.VERSION,

                "model_count": len(models),

                "architecture": {
                    "model_fusion_engine":
                        (
                            "score_engine."
                            "intelligence."
                            "model_fusion_engine."
                            "ModelFusionEngine"
                        ),

                    "probability_engine":
                        (
                            "score_engine."
                            "intelligence."
                            "probability_engine."
                            "ProbabilityEngine"
                        ),

                    "fusion_score_engine":
                        (
                            "score_engine."
                            "fusion_score_engine."
                            "FusionScoreEngine"
                        ),

                    "recommendation_engine":
                        (
                            "recommend."
                            "recommendation_engine."
                            "RecommendationEngine"
                        ),
                },

                # V5.2.2 mode information
                "requested_mode":
                    pipeline_request.mode,

                "executed_modes":
                    (
                        self._mode_sequence(
                            pipeline_request.mode
                        )
                    ),

                "mode_counts":
                    mode_counts,

                "mode_candidate_counts":
                    mode_candidate_counts,

                "mode_results":
                    {
                        mode: {
                            "recommendation_count":
                                len(
                                    data.get(
                                        "recommendations",
                                        [],
                                    )
                                ),
                            "candidate_count":
                                self._safe_len(
                                    data.get(
                                        "optimized",
                                        [],
                                    )
                                ),
                            "error":
                                data.get(
                                    "error"
                                ),
                        }
                        for mode, data
                        in mode_results.items()
                    },

                "candidate_count_raw":
                    self._safe_len(
                        candidates
                    ),

                "candidate_count_effective":
                    effective_candidate_count,

                "total_recommendation_cost":
                    total_recommendation_cost,

                "recommendation_cost_by_mode":
                    cost_by_mode,

                "budget":
                    pipeline_request.budget,

                "budget_scope":
                    (
                        "per_mode"
                        if pipeline_request.mode == "all"
                        else "single_mode"
                    ),

                "budget_remaining":
                    (
                        min(
                            max(
                                float(pipeline_request.budget)
                                - float(cost),
                                0.0,
                            )
                            for cost in cost_by_mode.values()
                        )
                        if pipeline_request.mode == "all" and cost_by_mode
                        else max(
                            float(pipeline_request.budget)
                            - total_recommendation_cost,
                            0.0,
                        )
                    ),

                "all_mode_expanded":
                    pipeline_request.mode == "all",
            }

            # ====================================================
            # V5.3 BettingPlan / Calculator metadata
            # ====================================================

            if pipeline_request.betting_plan is not None:
                metadata["v5_3_locked_plan"] = True

                metadata["betting_plan"] = {
                    "mode":
                        pipeline_request.betting_plan.mode,

                    "append":
                        bool(
                            pipeline_request.betting_plan.append
                        ),

                    "budget":
                        pipeline_request.betting_plan.budget,

                    "front_dan_count":
                        pipeline_request.betting_plan.front_dan_count,

                    "front_tuo_count":
                        pipeline_request.betting_plan.front_tuo_count,

                    "back_dan_count":
                        pipeline_request.betting_plan.back_dan_count,

                    "back_tuo_count":
                        pipeline_request.betting_plan.back_tuo_count,
                }

                metadata["calculation"] = (
                    pipeline_request.metadata.get(
                        "calculation",
                        {},
                    )
                )

            result = PipelineResult(
                success=True,
                budget=pipeline_request.budget,
                append=pipeline_request.append,
                mode=pipeline_request.mode,
                recommendations=recommendations,
                candidate_count=effective_candidate_count,
                selected_count=len(recommendations),
                nearest_budget=nearest_budget,
                metadata=metadata,
                errors=errors,
            )

            self.last_result = result

            return result

        except Exception as exc:
            errors.append(str(exc))

            result = PipelineResult(
                success=False,
                budget=pipeline_request.budget,
                append=pipeline_request.append,
                mode=pipeline_request.mode,
                recommendations=[],
                candidate_count=self._safe_len(
                    self.last_candidates
                ),
                selected_count=0,
                nearest_budget=None,
                metadata={
                    "version": (
                        dict(self.version_info)
                        if self.version_info
                        else {
                            "system": "DLT-LAB V5.2",
                            "pipeline": self.VERSION,
                        }
                    ),
                    "pipeline_version": self.VERSION,
                    "requested_mode":
                        pipeline_request.mode,
                    "executed_modes":
                        self._mode_sequence(
                            pipeline_request.mode
                        ),
                    "architecture": {
                        "model_fusion_engine":
                            (
                                "score_engine."
                                "intelligence."
                                "model_fusion_engine."
                                "ModelFusionEngine"
                            ),
                        "fusion_score_engine":
                            (
                                "score_engine."
                                "fusion_score_engine."
                                "FusionScoreEngine"
                            ),
                    },
                },
                errors=errors,
            )

            self.last_result = result

            return result

    # ============================================================
    # Simple Recommend API
    # ============================================================

    def recommend(
        self,
        budget,
        append=False,
        mode="single",
        top_n=10,
        candidates=None,
        context=None,
        history=None,
    ):

        result = self.recommendation_engine.recommend(
            budget=budget,
            append=append,
            mode=mode,
            top_n=top_n,
            candidates=candidates or [],
            context=context,
            history=history,
        )

        self.last_recommendations = result

        return result

    # ============================================================
    # Validate
    # ============================================================

    def validate(
        self,
        result,
        budget=None,
    ):

        if self.validator is None:
            return result

        method = getattr(
            self.validator,
            "validate",
            None
        )

        if not callable(method):
            return result

        # 正式接口
        try:

            validated = method(
                result,
                budget=budget,
                raise_error=False,
            )

            if validated is not None:
                return validated

        except TypeError:
            pass

        # 旧接口
        try:

            validated = method(
                result
            )

            if validated is not None:
                return validated

        except TypeError:
            pass

        return result

    # ============================================================
    # Learning
    # ============================================================

    def learn(
        self,
        predictions,
        actual_numbers,
        issue=None,
        draw_date=None,
        top_n=None,
    ):

        if predictions is None:
            raise PipelineError(
                "predictions 不能为空"
            )

        if actual_numbers is None:
            raise PipelineError(
                "actual_numbers 不能为空"
            )

        method = getattr(
            self.learning_engine,
            "evaluate",
            None
        )

        if not callable(method):
            raise PipelineError(
                "LearningEngine 缺少 evaluate 接口"
            )

        try:

            return method(
                predictions=predictions,
                actual_numbers=actual_numbers,
                issue=issue,
                draw_date=draw_date,
                top_n=top_n,
                save=True,
            )

        except TypeError:

            return method(
                predictions,
                actual_numbers,
            )

    # ============================================================
    # Learning Status
    # ============================================================

    def learning_status(self):

        method = getattr(
            self.learning_engine,
            "status",
            None
        )

        if callable(method):
            return method()

        return {}

    # ============================================================
    # Model Ranking
    # ============================================================

    def rank_models(
        self,
        metric="average_f1",
    ):

        method = getattr(
            self.learning_engine,
            "rank_models",
            None
        )

        if callable(method):
            return method(
                metric=metric
            )

        return []

    # ============================================================
    # Repository Status
    # ============================================================

    def repository_status(self):

        method = getattr(
            self.repository,
            "status",
            None
        )

        if callable(method):
            return method()

        return {}

    # ============================================================
    # Analyze Models
    # ============================================================

    def analyze_models(self):

        method = getattr(
            self.performance_analyzer,
            "analyze_all_models",
            None
        )

        if callable(method):
            return method()

        return {}

    # ============================================================
    # V5.3 BettingPlan Adapter
    # ============================================================

    @staticmethod
    def _prepare_betting_plan_request(
        request: PipelineRequest,
    ) -> PipelineRequest:
        """
        V5.3：将 BettingPlan 转换成 Pipeline 当前使用的标准请求。

        业务边界：

            单式：
                推荐注数由 request.top_n 决定。
                预算不参与单式推荐注数的确定。
                Calculator 只负责计算指定注数对应的金额。
                原始 BettingPlan 预算保留在元数据中供追溯。

            胆拖：
                不接收用户 budget。
                Calculator 根据已选择的胆拖结构计算：
                    注数
                    基本投注金额
                    追加金额
                    总金额

                Pipeline 只使用这个已经确定的方案，
                不再通过 BudgetOptimizer 重新寻找胆拖结构。
        """

        plan = request.betting_plan

        if plan is None:
            return request

        if not isinstance(plan, BettingPlan):
            raise PipelineError(
                "betting_plan 必须是 BettingPlan"
            )

        calculator = DLTCalculator()

        try:
            if plan.mode == "single":
                # 新单式规则：注数来自请求，不从用户预算反推。
                requested_count = int(request.top_n)

                if requested_count <= 0:
                    raise ValueError("top_n 必须大于0")

                unit_price = 3 if plan.append else 2

                # 为兼容旧 Calculator，使用按指定注数计算出的金额
                # 构造内部计算方案，不改变 Calculator 的旧接口。
                calculation_plan = BettingPlan.single(
                    budget=requested_count * unit_price,
                    append=plan.append,
                )

                calculation = calculator.calculate(
                    calculation_plan
                )
            else:
                # 胆拖继续使用原有计算路径，不作修改。
                calculation = calculator.calculate(plan)

        except Exception as exc:
            raise PipelineError(
                f"投注方案计算失败: {exc}"
            ) from exc


        # --------------------------------------------------------
        # 保存 V5.3 方案与计算结果
        # --------------------------------------------------------

        metadata = dict(
            request.metadata or {}
        )

        metadata["v5_3_locked_plan"] = True

        metadata["betting_plan"] = {
            "mode": plan.mode,
            "append": bool(plan.append),
            "budget": plan.budget,
            "front_dan_count":
                plan.front_dan_count,
            "front_tuo_count":
                plan.front_tuo_count,
            "back_dan_count":
                plan.back_dan_count,
            "back_tuo_count":
                plan.back_tuo_count,
        }

        metadata["calculation"] = (
            calculation.to_dict()
        )

        request.metadata = metadata

        # --------------------------------------------------------
        # 方案决定模式与追加状态
        # --------------------------------------------------------

        request.mode = plan.mode

        request.append = bool(
            plan.append
        )

        # --------------------------------------------------------
        # 单式
        # --------------------------------------------------------

        if plan.mode == "single":

            request.budget = float(
                calculation.total_amount

            )

            request.dantuo_config = None

            return request

        # --------------------------------------------------------
        # 胆拖
        # --------------------------------------------------------

        # 胆拖没有用户预算。
        # 这里的 budget 只是 Pipeline 内部实际方案金额，
        # 不代表用户事先输入预算。
        request.budget = float(
            calculation.total_amount
        )

        # 用户选择的结构原样锁定。
        request.dantuo_config = {
            "front_dan_count":
                plan.front_dan_count,

            "front_tuo_count":
                plan.front_tuo_count,

            "back_dan_count":
                plan.back_dan_count,

            "back_tuo_count":
                plan.back_tuo_count,
        }

        # 已经确定方案，不再按预算搜索最近方案。
        request.nearest_budget = False

        return request

    # ============================================================
    # Request Validation
    # ============================================================

    @staticmethod
    def _validate_request(
        request: PipelineRequest
    ):
        """
        校验推荐请求。

        规则：
        1. 单式模式允许 budget=None，不要求用户预先设置预算。
        2. 只要明确传入预算，就必须是大于 0 的有限数值。
        3. 胆拖、混合及全部模式仍要求提供有效预算。
        4. 所有模式均要求 top_n 为正整数。
        """

        import math

        # 1. 校验推荐模式
        mode = (
            str(request.mode or "single")
            .strip()
            .lower()
        )

        valid_modes = {
            "single",
            "dantuo",
            "mixed",
            "all",
        }

        if mode not in valid_modes:
            raise PipelineError(
                f"不支持的模式: {request.mode}"
            )

        # 2. 校验预算
        budget_value = request.budget

        if budget_value is None:
            # 单式可以不预设预算；
            # 其他模式仍要求明确提供预算。
            if mode != "single":
                raise PipelineError(
                    "当前模式必须提供有效预算金额"
                )

        else:
            try:
                budget = float(budget_value)

            except (
                TypeError,
                ValueError,
            ):
                raise PipelineError(
                    "预算必须是数字"
                )

            if (
                not math.isfinite(budget)
                or budget <= 0
            ):
                raise PipelineError(
                    "预算必须是大于0的有限数值"
                )

        # 3. 校验推荐注数
        try:
            top_n = int(request.top_n)

        except (
            TypeError,
            ValueError,
        ):
            raise PipelineError(
                "top_n 必须是整数"
            )

        if top_n <= 0:
            raise PipelineError(
                "top_n 必须大于0"
            )
    # ============================================================
    # Mode
    # ============================================================

    @staticmethod
    def _normalize_mode(mode):

        mode = str(
            mode
        ).strip().lower()

        aliases = {

            "dan_tuo":
                "dantuo",

            "胆拖":
                "dantuo",

            "单式":
                "single",

            "混合":
                "mixed",

            "全部":
                "all",
        }

        return aliases.get(
            mode,
            mode
        )

    # ============================================================
    # Normalize Recommendations
    # ============================================================

    @staticmethod
    def _normalize_recommendations(
        value
    ):

        if value is None:
            return []

        if isinstance(
            value,
            dict
        ):

            if isinstance(
                value.get(
                    "recommendations"
                ),
                list
            ):

                return list(
                    value[
                        "recommendations"
                    ]
                )

            if isinstance(
                value.get(
                    "data"
                ),
                list
            ):

                return list(
                    value[
                        "data"
                    ]
                )

            return [value]

        if isinstance(
            value,
            (list, tuple)
        ):

            return list(value)

        return [value]

    # ============================================================
    # Sort / Limit
    # ============================================================

    @staticmethod
    def _deduplicate_single_tickets(recommendations):
        """
        ?????????

        ????????????????????????
        ??????????????
        """
        data = DLTRecommendationPipeline._normalize_recommendations(
            recommendations
        )

        def score(item):
            if not isinstance(item, dict):
                return 0.0

            for key in (
                "final_score",
                "score",
                "total_score",
                "strategy_score",
            ):
                value = item.get(key)
                if value is None:
                    continue

                try:
                    return float(value)
                except (TypeError, ValueError):
                    continue

            return 0.0

        data.sort(key=score, reverse=True)

        unique = []
        seen = set()

        for item in data:
            if not isinstance(item, dict):
                unique.append(item)
                continue

            front = item.get("front")
            back = item.get("back")

            if not isinstance(front, (list, tuple)):
                unique.append(item)
                continue

            if not isinstance(back, (list, tuple)):
                unique.append(item)
                continue

            try:
                ticket_key = (
                    tuple(sorted(int(n) for n in front)),
                    tuple(sorted(int(n) for n in back)),
                )
            except (TypeError, ValueError):
                unique.append(item)
                continue

            if ticket_key in seen:
                continue

            seen.add(ticket_key)
            unique.append(item)

        return unique

    @staticmethod
    def _sort_and_limit(
        recommendations,
        top_n,
    ):

        data = (
            DLTRecommendationPipeline
            ._normalize_recommendations(
                recommendations
            )
        )

        def score(item):

            if not isinstance(
                item,
                dict
            ):
                return 0.0

            for key in (
                "final_score",
                "score",
                "total_score",
                "strategy_score",
            ):
                value = item.get(key)
                if value is None:
                    continue

                try:
                    return float(value)
                except (
                    TypeError,
                    ValueError,
                ):
                    continue

            return 0.0

        data.sort(
            key=score,
            reverse=True,
        )

        for index, item in enumerate(
            data,
            start=1,
        ):

            if isinstance(
                item,
                dict
            ):

                item["rank"] = index

        return data[
            :int(top_n)
        ]

    # ============================================================
    # Flatten Schemes
    # ============================================================

    @staticmethod
    def _flatten_schemes(
        schemes
    ):

        if schemes is None:
            return []

        if isinstance(
            schemes,
            dict
        ):

            if isinstance(
                schemes.get(
                    "schemes"
                ),
                list
            ):

                return list(
                    schemes[
                        "schemes"
                    ]
                )

            return [schemes]

        if isinstance(
            schemes,
            (list, tuple)
        ):

            return list(schemes)

        return []

    # ============================================================
    # Convert Number Scores
    # ============================================================

    @staticmethod
    def _convert_number_scores(
        values
    ):

        if isinstance(
            values,
            dict
        ):

            return {
                int(k): float(v)
                for k, v
                in values.items()
            }

        if isinstance(
            values,
            list
        ):

            result = {}

            for item in values:

                if not isinstance(
                    item,
                    dict
                ):
                    continue

                try:

                    number = int(
                        item.get(
                            "number",
                            item.get(
                                "num"
                            )
                        )
                    )

                    score = float(
                        item.get(
                            "score",
                            item.get(
                                "probability",
                                0.0
                            )
                        )
                    )

                    result[
                        number
                    ] = score

                except (
                    TypeError,
                    ValueError
                ):

                    continue

            return result

        return {}

    # ============================================================
    # Find Nearest Budget
    # ============================================================

    @staticmethod
    def _find_nearest_budget(
        result,
        target,
    ):

        if isinstance(
            result,
            dict
        ):

            for key in (
                "nearest_budget",
                "actual_budget",
                "selected_budget",
                "total_cost",
            ):

                value = result.get(
                    key
                )

                if value is not None:

                    try:
                        return float(
                            value
                        )
                    except (
                        TypeError,
                        ValueError
                    ):
                        pass

        return None

    # ============================================================
    # Safe Len
    # ============================================================

    @staticmethod
    def _safe_len(value):

        try:
            return len(value)

        except Exception:
            return 0

    # ============================================================
    # Info
    # ============================================================

    def info(self):

        return {

            "version":
                self.VERSION,

            "model_fusion_engine":
                self.model_fusion_engine
                .__class__
                .__module__,

            "model_fusion_engine_class":
                self.model_fusion_engine
                .__class__
                .__name__,

            "probability_engine":
                self.probability_engine
                .__class__
                .__module__,

            "fusion_score_engine":
                self.fusion_score_engine
                .__class__
                .__module__,

            "recommendation_engine":
                self.recommendation_engine
                .__class__
                .__module__,
        }


# ============================================================
# 便利函数
# ============================================================

def run_recommendation(
    budget=20,
    append=False,
    mode="single",
    top_n=10,
    history=None,
    context=None,
    dantuo_config=None,
    betting_plan=None,
    feature_pipeline=None,
    predictor=None,
    model_fusion_engine=None,
    probability_engine=None,
    final_scorer=None,
    number_scorer=None,
    scheme_generator=None,
    candidate_generator=None,
    budget_optimizer=None,
    recommendation_engine=None,
    learning_engine=None,
    validator=None,
    adaptive_weight=None,
    repository=None,
    performance_analyzer=None,
    fusion_score_engine=None,
    db_path=None,
    version_info=None,
    request=None,
    **components,
) -> PipelineResult:
    """
    V5.2.2 模块级统一入口。

    同时支持：
        run_recommendation(budget=30, ...)
        run_recommendation(request=PipelineRequest(...))

    所有核心组件均可依赖注入，便于测试与正式运行。
    """
    if isinstance(request, PipelineRequest):
        pipeline_request = request
    else:
        pipeline_request = PipelineRequest(
            budget=budget,
            append=append,
            mode=mode,
            top_n=top_n,
            dantuo_config=dantuo_config,
            history=history,
            context=context,
            betting_plan=betting_plan,
        )

    injected = dict(components)
    explicit = {
        "db_path": db_path,
        "feature_pipeline": feature_pipeline,
        "predictor": predictor,
        "model_fusion_engine": model_fusion_engine,
        "probability_engine": probability_engine,
        "final_scorer": final_scorer,
        "number_scorer": number_scorer,
        "scheme_generator": scheme_generator,
        "budget_optimizer": budget_optimizer,
        "recommendation_engine": recommendation_engine,
        "candidate_generator": candidate_generator,
        "learning_engine": learning_engine,
        "validator": validator,
        "adaptive_weight": adaptive_weight,
        "repository": repository,
        "performance_analyzer": performance_analyzer,
        "fusion_score_engine": fusion_score_engine,
        "version_info": version_info,
    }

    for name, value in explicit.items():
        if value is not None:
            injected[name] = value

    pipeline = DLTRecommendationPipeline(**injected)

    return pipeline.run(
        request=pipeline_request,
        history=pipeline_request.history,
    )


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":

    print(
        "DLT-LAB V5.2.2 Recommendation Pipeline"
    )

    print(
        "UTF-8 中文输出测试：正常"
    )

    try:

        pipeline = (
            DLTRecommendationPipeline()
        )

        print(
            f"✓ Pipeline 初始化成功: "
            f"{pipeline.VERSION}"
        )

        print(
            "✓ Model Fusion Engine: "
            f"{pipeline.model_fusion_engine.__class__.__module__}"
        )

        print(
            "✓ Probability Engine: "
            f"{pipeline.probability_engine.__class__.__module__}"
        )

        print(
            "✓ Fusion Score Engine: "
            f"{pipeline.fusion_score_engine.VERSION}"
        )

        print(
            "✓ Recommendation Engine: "
            f"{pipeline.recommendation_engine.__class__.__module__}"
        )

    except Exception as exc:

        print(
            f"✗ Pipeline 初始化失败: {exc}"
        )