# -*- coding: utf-8 -*-

"""
DLT-LAB V5.0
Learning Bridge

职责：

ScorePredictor
    ↓
LearningEngine
    ↓
LearningRepository
    ↓
PerformanceAnalyzer
    ↓
AdaptiveWeight

本模块不负责生成推荐号码。
只负责模型预测结果的历史评价与学习。
"""

from typing import Dict, Any, Optional


class V5LearningBridge:

    VERSION = "1.0.0"

    def __init__(
        self,
        learning_engine,
        performance_analyzer=None,
        adaptive_weight=None
    ):
        self.learning_engine = learning_engine
        self.performance_analyzer = performance_analyzer
        self.adaptive_weight = adaptive_weight

    # =========================================================
    # 1. 保存一次完整模型预测结果
    # =========================================================

    def evaluate_prediction(
        self,
        predictions: Dict[str, Any],
        actual_numbers,
        issue: Optional[str] = None,
        draw_date: Optional[str] = None,
        top_n: int = 10
    ) -> Dict[str, Any]:

        if not isinstance(predictions, dict):
            raise TypeError(
                "predictions必须是dict"
            )

        if not predictions:
            raise ValueError(
                "predictions不能为空"
            )

        result = self.learning_engine.evaluate(
            predictions=predictions,
            actual_numbers=actual_numbers,
            issue=issue,
            draw_date=draw_date,
            top_n=top_n,
            save=True
        )

        return result

    # =========================================================
    # 2. 单模型评价
    # =========================================================

    def evaluate_model(
        self,
        model_name: str,
        prediction: Any,
        actual_numbers,
        top_n: int = 10
    ) -> Dict[str, Any]:

        return self.learning_engine.evaluate_model(
            model_name=model_name,
            prediction=prediction,
            actual_numbers=actual_numbers,
            top_n=top_n
        )

    # =========================================================
    # 3. 获取所有模型表现
    # =========================================================

    def analyze_models(self):

        if self.performance_analyzer is None:
            return {}

        return (
            self.performance_analyzer
            .analyze_all_models()
        )

    # =========================================================
    # 4. 模型排名
    # =========================================================

    def rank_models(self):

        if self.performance_analyzer is None:
            return []

        return (
            self.performance_analyzer
            .rank_models()
        )

    # =========================================================
    # 5. 重新计算Adaptive Weight
    # =========================================================

    def calculate_weights(
        self,
        model_names=None,
        previous_weights=None
    ):

        if self.adaptive_weight is None:
            return {}

        return (
            self.adaptive_weight
            .calculate_weights(
                model_names=model_names,
                previous_weights=previous_weights
            )
        )

    # =========================================================
    # 6. 完整学习闭环
    # =========================================================

    def learn_from_result(
        self,
        predictions,
        actual_numbers,
        issue=None,
        draw_date=None,
        model_names=None,
        previous_weights=None
    ):

        evaluation = self.evaluate_prediction(
            predictions=predictions,
            actual_numbers=actual_numbers,
            issue=issue,
            draw_date=draw_date
        )

        analysis = self.analyze_models()

        ranking = self.rank_models()

        weights = self.calculate_weights(
            model_names=model_names,
            previous_weights=previous_weights
        )

        return {
            "version": self.VERSION,
            "evaluation": evaluation,
            "analysis": analysis,
            "ranking": ranking,
            "weights": weights
        }

    # =========================================================
    # 7. 状态
    # =========================================================

    def status(self):

        return self.learning_engine.status()