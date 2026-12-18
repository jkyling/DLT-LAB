"""
DLT-LAB V5.1

Smart Recommend Engine
======================

智能推荐主引擎

职责：

    CandidateGenerator
            ↓
       候选组合生成
            ↓
       策略预评分
            ↓
        TOP N

说明：

    V5.1 CandidateGenerator.generate()
    已统一为：

        generate(
            count=100,
            rank=True
        )

    因此本模块不再使用旧版：

        generate(
            front_scores,
            back_scores,
            count
        )

版本：
    5.1.0
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from recommend.candidate_generator import (
    CandidateGenerator,
)


class SmartRecommendError(Exception):
    """
    SmartRecommend 专用异常。
    """

    pass


class SmartRecommend:
    """
    DLT-LAB V5.1 智能推荐引擎。

    当前职责：

        1. 创建 CandidateGenerator
        2. 生成候选组合
        3. 按 CandidateGenerator 策略评分排序
        4. 返回 TOP N

    后续可以继续接入：

        ModelFusionEngine
        ProbabilityEngine
        RecommendationEngine
        RecommendationValidator
    """

    VERSION = "5.1.0"

    def __init__(
        self,
        candidate_count: int = 100,
        generator: Optional[
            CandidateGenerator
        ] = None,
    ):
        """
        Parameters
        ----------
        candidate_count:
            候选组合生成数量。

        generator:
            可选的 CandidateGenerator。
            方便测试和后续注入。
        """

        if candidate_count <= 0:
            raise ValueError(
                "candidate_count必须大于0"
            )

        self.generator = (
            generator
            if generator is not None
            else CandidateGenerator()
        )

        self.candidate_count = int(
            candidate_count
        )

        self.last_candidates = None
        self.last_result = None

    # ==========================================================
    # 推荐
    # ==========================================================

    def recommend(
        self,
        front_scores=None,
        back_scores=None,
        top: int = 10,
        *,
        history=None,
        candidate_count=None,
    ):
        """
        生成最终推荐。

        兼容旧接口：

            recommend(
                front_scores,
                back_scores,
                top=10
            )

        但 V5.1 中：

            front_scores
            back_scores

        不再直接传递给 CandidateGenerator。

        候选生成统一使用：

            CandidateGenerator.generate(
                count=count,
                rank=True
            )

        Parameters
        ----------
        front_scores:
            保留旧接口兼容性。

        back_scores:
            保留旧接口兼容性。

        top:
            最终返回数量。

        history:
            可选历史开奖数据。

        candidate_count:
            可覆盖默认候选数量。
        """

        if top <= 0:
            raise ValueError(
                "top必须大于0"
            )

        # ------------------------------------------------------
        # 更新历史数据
        # ------------------------------------------------------

        if history is not None:

            setter = getattr(
                self.generator,
                "set_history",
                None,
            )

            if callable(setter):

                setter(
                    history
                )

        # ------------------------------------------------------
        # 候选数量
        # ------------------------------------------------------

        count = (
            self.candidate_count
            if candidate_count is None
            else int(candidate_count)
        )

        if count <= 0:
            raise ValueError(
                "candidate_count必须大于0"
            )

        # ------------------------------------------------------
        # V5.1 CandidateGenerator
        # ------------------------------------------------------

        try:

            candidates = (
                self.generator.generate(
                    count=count,
                    rank=True,
                )
            )

        except TypeError as exc:

            raise SmartRecommendError(
                "CandidateGenerator接口不兼容。"
                "当前V5.1要求generate("
                "count=..., rank=True"
                ")"
            ) from exc

        # ------------------------------------------------------
        # 基础检查
        # ------------------------------------------------------

        if candidates is None:

            raise SmartRecommendError(
                "CandidateGenerator没有返回候选"
            )

        if not isinstance(
            candidates,
            list,
        ):

            candidates = list(
                candidates
            )

        self.last_candidates = (
            candidates
        )

        # ------------------------------------------------------
        # TOP N
        # ------------------------------------------------------

        result = candidates[
            :min(
                int(top),
                len(candidates),
            )
        ]

        self.last_result = result

        return result

    # ==========================================================
    # 直接生成候选
    # ==========================================================

    def generate_candidates(
        self,
        count=None,
        rank=True,
    ):
        """
        直接调用 CandidateGenerator。

        用于测试和上层 Pipeline。
        """

        if count is None:

            count = (
                self.candidate_count
            )

        if count <= 0:

            raise ValueError(
                "count必须大于0"
            )

        result = (
            self.generator.generate(
                count=int(count),
                rank=bool(rank),
            )
        )

        self.last_candidates = result

        return result

    # ==========================================================
    # TOP N
    # ==========================================================

    def top(
        self,
        top=10,
        count=None,
    ):
        """
        生成候选并返回 TOP N。
        """

        return self.recommend(
            top=top,
            candidate_count=count,
        )

    # ==========================================================
    # 信息
    # ==========================================================

    def info(self) -> Dict[str, Any]:
        """
        返回 SmartRecommend 状态。
        """

        generator_info = {}

        method = getattr(
            self.generator,
            "info",
            None,
        )

        if callable(method):

            try:

                generator_info = (
                    method()
                )

            except Exception:

                generator_info = {}

        return {
            "version":
                self.VERSION,

            "name":
                "Smart Recommend",

            "candidate_count":
                self.candidate_count,

            "generator":
                generator_info,
        }


# ==============================================================
# Smoke Test
# ==============================================================

if __name__ == "__main__":

    print("=" * 72)
    print(
        "DLT-LAB V5.1 SmartRecommend Smoke Test"
    )
    print("=" * 72)

    try:

        engine = SmartRecommend(
            candidate_count=100
        )

        print(
            f"✓ Engine Version: "
            f"{engine.VERSION}"
        )

        print(
            "✓ Generator:"
        )

        print(
            engine.generator.info()
        )

        result = engine.recommend(
            top=10
        )

        print()
        print(
            f"✓ Candidate Count: "
            f"{len(engine.last_candidates)}"
        )

        print(
            f"✓ Recommendation Count: "
            f"{len(result)}"
        )

        print()

        for index, item in enumerate(
            result,
            start=1
        ):

            print(
                f"{index:02d}. "
                f"前区={item.get('front')} "
                f"后区={item.get('back')} "
                f"score="
                f"{item.get('strategy_score', 0):.4f}"
            )

        print()
        print("=" * 72)
        print(
            "✓ SmartRecommend Smoke Test PASS"
        )
        print("=" * 72)

    except Exception as exc:

        print()
        print("=" * 72)
        print(
            "❌ SmartRecommend Smoke Test FAIL"
        )
        print(
            f"错误类型: "
            f"{type(exc).__name__}"
        )
        print(
            f"错误信息: "
            f"{exc}"
        )
        print("=" * 72)

        raise