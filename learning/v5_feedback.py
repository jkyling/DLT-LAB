# -*- coding: utf-8 -*-

"""
DLT-LAB V5.0
模型预测反馈桥接器

负责：

Prediction
    ↓
Actual Draw
    ↓
LearningEngine.evaluate()
    ↓
LearningRepository
"""

from typing import Dict, Any, Optional


class V5Feedback:

    VERSION = "1.0.0"

    def __init__(
        self,
        learning_engine
    ):

        self.learning_engine = (
            learning_engine
        )

    # ========================================================
    # 评价一次完整模型预测
    # ========================================================

    def evaluate(
        self,
        predictions: Dict[str, Any],
        actual_numbers,
        issue: Optional[str] = None,
        draw_date: Optional[str] = None
    ):

        if not isinstance(
            predictions,
            dict
        ):

            raise TypeError(
                "predictions必须是dict"
            )

        return self.learning_engine.evaluate(

            predictions=predictions,

            actual_numbers=
                actual_numbers,

            issue=issue,

            draw_date=
                draw_date,

            save=True
        )

    # ========================================================
    # 评价单个模型
    # ========================================================

    def evaluate_model(
        self,
        model_name,
        prediction,
        actual_numbers
    ):

        return (
            self.learning_engine
            .evaluate_model(

                model_name=
                    model_name,

                prediction=
                    prediction,

                actual_numbers=
                    actual_numbers,

                top_n=10
            )
        )

    # ========================================================
    # 获取当前模型排名
    # ========================================================

    def rank_models(
        self,
        metric="average_f1"
    ):

        return (
            self.learning_engine
            .rank_models(
                metric=metric
            )
        )

    # ========================================================
    # 获取状态
    # ========================================================

    def status(self):

        return (
            self.learning_engine
            .status()
        )