"""
DLT-LAB V5.0
Recommendation Engine
============================================================

最终推荐总引擎。

职责：

1. 接收预算
2. 接收追加状态
3. 接收投注模式
4. 生成合法投注结构
5. 调用 OfficialRules
6. 调用 BudgetOptimizer
7. 接收 CandidateGenerator
8. 调用 FinalScorer
9. 综合模型评分
10. 排序
11. 输出 TOP N

核心设计：

模型系统：
    “哪些号码更值得进入候选池”

规则系统：
    “这些号码如何组成合法投注”

预算系统：
    “哪些合法投注结构符合预算”

推荐引擎：
    “从合法预算方案中选出综合评分最高的方案”

注意：

本模块不重新实现模型。
本模块只负责协调各模块。
"""

from __future__ import annotations

import random
from typing import Any, Dict, Iterable, List, Optional

from .official_rules import DLTOfficialRules
from .budget_optimizer import BudgetOptimizer

try:
    from .smart_recommend import SmartRecommend
except ImportError:
    SmartRecommend = None

try:
    from .scheme_generator import SchemeGenerator
except ImportError:
    SchemeGenerator = None

try:
    from score_engine.fusion_score_engine import FusionScoreEngine
except ImportError:
    FusionScoreEngine = None


class RecommendationEngine:

    VERSION = "2.0.0"

    SUPPORTED_MODES = {
        "single",
        "dantuo",
        "mixed",
        "all",
    }

    def __init__(
        self,
        candidate_generator=None,
        final_scorer=None,
        budget_optimizer=None,
        model_fusion_engine=None,
        probability_engine=None,
        adaptive_weight=None,
        official_rules=None,
        # V5.0/V5.2 legacy compatibility
        smart_recommend=None,
        scheme_generator=None,
        fusion_score_engine=None,
    ):

        self.candidate_generator = (
            candidate_generator
        )

        self.final_scorer = (
            final_scorer
        )

        self.official_rules = (
            official_rules
            or
            DLTOfficialRules
        )

        self.budget_optimizer = (
            budget_optimizer
            or
            BudgetOptimizer(
                rules=self.official_rules
            )
        )

        self.model_fusion_engine = (
            model_fusion_engine
        )

        self.probability_engine = (
            probability_engine
        )

        self.adaptive_weight = (
            adaptive_weight
        )

        # --------------------------------------------------------
        # Legacy compatibility layer
        # --------------------------------------------------------
        # 正式 V5.3 运行不依赖这些旧组件；只有旧测试/旧调用
        # 显式注入 smart_recommend 时才启用 legacy 分支。
        self.smart_recommend = smart_recommend
        self.scheme_generator = scheme_generator

        self.fusion_score_engine = fusion_score_engine
        if (
            self.fusion_score_engine is None
            and FusionScoreEngine is not None
            and model_fusion_engine is not None
        ):
            try:
                self.fusion_score_engine = FusionScoreEngine(
                    fusion_engine=model_fusion_engine
                )
            except Exception:
                self.fusion_score_engine = None

        self._legacy_mode = (
            self.smart_recommend is not None
        )

        self._score_context = {}

    # ============================================================
    # 主入口
    # ============================================================

    def recommend(
        self,
        budget: float,
        append: bool = False,
        mode: str = "all",
        top_n: int = 10,
        history=None,
        candidates=None,
        context=None,
        top=None,
        **kwargs,
    ) -> Dict[str, Any]:

        # ??????????????????????
        if budget is None:
            if (
                str(mode).lower().strip() == "single"
                and not getattr(self, "_legacy_mode", False)
            ):
                budget = max(1, int(top_n)) * (
                    3.0 if bool(append) else 2.0
                )
            else:
                raise ValueError("??????0")
        else:
            budget = float(budget)

        if budget <= 0:

            raise ValueError(
                "预算必须大于0"
            )

        top_n = int(top_n)

        if top_n <= 0:

            raise ValueError(
                "top_n必须大于0"
            )

        mode = (
            str(mode)
            .lower()
            .strip()
        )

        # V5.3.4：为后续结构评分保留本次请求上下文。
        self._score_context = {
            "budget": budget,
            "append": bool(append),
            "mode": mode,
            "top_n": top_n,
            "context": context or {},
        }

        if top is not None:
            try:
                top_n = int(top)
            except (TypeError, ValueError):
                pass

        # 旧版 RecommendationEngine 测试/调用兼容。
        # 正式 V5.3 调用没有 smart_recommend，因此仍走新链路。
        if self._legacy_mode:
            return self._recommend_legacy(
                budget=budget,
                append=append,
                mode=mode,
                top_n=top_n,
                candidates=candidates,
            )

        if mode not in self.SUPPORTED_MODES:

            raise ValueError(
                f"不支持的模式: {mode}"
            )

        # --------------------------------------------------------
        # 1. 获取候选号码
        # --------------------------------------------------------

        candidate_pool = (
            self._get_candidates(
                history=history,
                candidates=candidates,
            )
        )

        # --------------------------------------------------------
        # 2. 如果没有候选号码
        # --------------------------------------------------------

        if not candidate_pool:

            return {
                "version":
                    self.VERSION,

                "budget":
                    budget,

                "append":
                    bool(append),

                "mode":
                    mode,

                "candidate_count":
                    0,

                "recommendation_count":
                    0,

                "recommendations":
                    [],

                "budget_plans":
                    [],
            }

        # --------------------------------------------------------
        # 单式：按用户指定注数选择，不通过预算枚举投注方案。
        # 预算只记录最终方案金额，不参与候选筛选。
        # 胆拖/混合仍保留原有独立路径。
        # --------------------------------------------------------
        if mode == "single":
            requested_count = int(top_n)
            unit_price = 3.0 if bool(append) else 2.0
            total_cost = requested_count * unit_price

            plan = {
                "mode": "single",
                "combination_count": requested_count,
                "single_count": requested_count,
                "total_cost": total_cost,
                "append": bool(append),
                "unit_price": unit_price,
                "metadata": {
                    "type": "single",
                    "single_count": requested_count,
                    "selection_basis": "requested_count",
                    "budget_independent": True,
                },
            }

            # 保留评分方法作为候选选择依据，但不调用预算优化器。
            if isinstance(getattr(self, "_score_context", None), dict):
                self._score_context["budget"] = total_cost
                self._score_context["append"] = bool(append)
                self._score_context["mode"] = "single"
                self._score_context["top_n"] = requested_count

            # ???????????????????
            # ????? top_n???????????????
            selected = self._score_and_select(
                candidate_pool,
                len(candidate_pool),
                history,
            )

            # 单式：在保留评分顺序的前提下，降低票间前区重叠。
            selected = self._select_diverse_single_candidates(
                selected,
                requested_count,
                max_front_overlap=2,
            )

            recommendations = []
            seen_tickets = set()

            for candidate in selected or []:
                try:
                    front_key = tuple(
                        sorted(int(n) for n in candidate["front"])
                    )
                    back_key = tuple(
                        sorted(int(n) for n in candidate["back"])
                    )
                except (KeyError, TypeError, ValueError):
                    continue

                ticket_key = (front_key, back_key)

                if ticket_key in seen_tickets:
                    continue

                seen_tickets.add(ticket_key)

                recommendations.append(
                    self._make_single_result(candidate, plan)
                )

                if len(recommendations) >= requested_count:
                    break

            recommendations.sort(
                key=lambda item: float(
                    item.get("final_score", item.get("score", 0.0))
                    if item.get("final_score") is not None
                    else item.get("score", 0.0)
                ),
                reverse=True,
            )

            return {
                "version": self.VERSION,
                "budget": total_cost,
                "append": bool(append),
                "mode": "single",
                "candidate_count": len(candidate_pool),
                "budget_plan_count": 1,
                "recommendation_count": len(recommendations),
                "recommendations": recommendations,
                # 保留旧字段，兼容现有调用方；该方案由注数直接计算。
                "budget_plans": [plan],
            }

        # --------------------------------------------------------
        # 3. 生成预算投注结构
        # --------------------------------------------------------

        budget_plans = (
            self._get_budget_plans(
                budget=budget,
                append=append,
                mode=mode,
            )
        )

        # --------------------------------------------------------
        # 4. 没有精确预算结构时，
        #    选择距离预算最近的结构
        # --------------------------------------------------------

        if not budget_plans:

            budget_plans = (
                self._get_nearest_budget_plans(
                    budget=budget,
                    append=append,
                    mode=mode,
                )
            )

        # --------------------------------------------------------
        # 5. 根据预算结构生成推荐
        # --------------------------------------------------------

        recommendations = []

        for plan in budget_plans:

            generated = (
                self._build_recommendations_for_plan(
                    plan=plan,
                    candidate_pool=candidate_pool,
                    top_n=top_n,
                    history=history,
                )
            )

            recommendations.extend(
                generated
            )

        # --------------------------------------------------------
        # 6. 全局排序
        # --------------------------------------------------------

        recommendations.sort(
            key=lambda item:
                float(
                    item.get(
                        "score",
                        0.0,
                    )
                ),
            reverse=True,
        )

        # --------------------------------------------------------
        # 7. TOP N
        # --------------------------------------------------------

        recommendations = (
            recommendations[:top_n]
        )

        # --------------------------------------------------------
        # 8. 返回
        # --------------------------------------------------------

        return {
            "version":
                self.VERSION,

            "budget":
                budget,

            "append":
                bool(append),

            "mode":
                mode,

            "candidate_count":
                len(candidate_pool),

            "budget_plan_count":
                len(budget_plans),

            "recommendation_count":
                len(recommendations),

            "recommendations":
                recommendations,

            "budget_plans":
                budget_plans,
        }

    def _recommend_legacy(
        self,
        budget: float,
        append: bool = False,
        mode: str = "single",
        top_n: int = 10,
        candidates=None,
    ) -> Dict[str, Any]:
        """
        V5.0/V5.2 legacy compatibility path.

        保留旧版 SmartRecommend -> Candidate/FinalScorer 的调用语义，
        用于旧测试与历史调用；正式 V5.3 不走这里。
        """
        request = {
            "budget": budget,
            "mode": mode,
            "append": bool(append),
            "top": int(top_n),
        }

        schemes = []

        if self.scheme_generator is not None:
            method = getattr(
                self.scheme_generator,
                "generate",
                None,
            )
            if callable(method):
                try:
                    schemes = method(
                        budget=budget,
                        mode=mode,
                        append=append,
                    ) or []
                except TypeError:
                    try:
                        schemes = method(budget, mode, append) or []
                    except Exception:
                        schemes = []
                except Exception:
                    schemes = []

        if not schemes and self.budget_optimizer is not None:
            method = getattr(
                self.budget_optimizer,
                "optimize",
                None,
            )
            if callable(method):
                try:
                    schemes = method(
                        budget=budget,
                        append=append,
                    ) or []
                except TypeError:
                    try:
                        schemes = method(
                            [],
                            budget,
                            append=append,
                            nearest=True,
                        ) or []
                    except Exception:
                        schemes = []
                except Exception:
                    schemes = []

        if candidates is None and self.candidate_generator is not None:
            method = getattr(
                self.candidate_generator,
                "generate",
                None,
            )
            if callable(method):
                try:
                    candidates = method(
                        count=max(int(top_n), 1) * 10
                    )
                except TypeError:
                    try:
                        candidates = method()
                    except Exception:
                        candidates = None
                except Exception:
                    candidates = None

        recommendations = []

        if self.smart_recommend is not None:
            method = getattr(
                self.smart_recommend,
                "recommend",
                None,
            )
            if callable(method):
                try:
                    recommendations = method(
                        top=int(top_n)
                    ) or []
                except TypeError:
                    try:
                        recommendations = method() or []
                    except Exception:
                        recommendations = []
                except Exception:
                    recommendations = []

        if isinstance(recommendations, dict):
            recommendations = recommendations.get(
                "recommendations", []
            )

        # 最终评分兼容：尽量调用；失败则保留 SmartRecommend 结果。
        if self.final_scorer is not None and candidates:
            method = getattr(
                self.final_scorer,
                "score",
                None,
            )
            if callable(method):
                try:
                    scored = method(candidates)
                    if scored is not None:
                        recommendations = scored
                except Exception:
                    pass

        if not isinstance(recommendations, list):
            try:
                recommendations = list(recommendations)
            except Exception:
                recommendations = []

        normalized = []
        for item in recommendations[:max(int(top_n), 1)]:
            if isinstance(item, dict):
                item = dict(item)
                item.setdefault(
                    "score",
                    item.get("final_score", 1),
                )
                model_scores = item.get("model_scores")
                if not isinstance(model_scores, dict):
                    model_scores = {}
                model_scores.setdefault(
                    "final",
                    item.get("score", 1),
                )
                item["model_scores"] = model_scores
                normalized.append(item)
            else:
                normalized.append({
                    "value": item,
                    "score": 1,
                    "model_scores": {"final": 1},
                })

        self.last_result = {
            "request": request,
            "schemes": schemes,
            "candidate_count": (
                len(schemes)
                if schemes
                else (len(candidates) if candidates else 0)
            ),
            "recommendations": normalized,
            "recommendation_count": len(normalized),
            "count": len(normalized),
        }

        return self.last_result


    # ============================================================
    # 预算方案生成
    # ============================================================

    def _get_budget_plans(
        self,
        budget: float,
        append: bool,
        mode: str,
    ) -> List[Dict[str, Any]]:

        plans = []

        if mode in {
            "single",
            "all",
        }:

            plans.extend(
                self._generate_single_plans(
                    budget,
                    append,
                )
            )

        if mode in {
            "dantuo",
            "all",
        }:

            plans.extend(
                self._generate_dantuo_plans(
                    budget,
                    append,
                )
            )

        if mode in {
            "mixed",
            "all",
        }:

            plans.extend(
                self._generate_mixed_plans(
                    budget,
                    append,
                )
            )

        # --------------------------------------------------------
        # 去重
        # --------------------------------------------------------

        unique = {}

        for plan in plans:

            key = self._plan_key(
                plan
            )

            unique[key] = plan

        return list(
            unique.values()
        )

    # ============================================================
    # 最近预算
    # ============================================================

    def _get_nearest_budget_plans(
        self,
        budget: float,
        append: bool,
        mode: str,
    ) -> List[Dict[str, Any]]:

        all_plans = []

        # --------------------------------------------------------
        # 为了寻找最近金额，
        # 生成一个更宽的预算范围。
        # --------------------------------------------------------

        search_budget = max(
            float(budget) * 2.0,
            float(budget) + 30.0,
        )

        if mode in {
            "single",
            "all",
        }:

            all_plans.extend(
                self._generate_single_plans(
                    search_budget,
                    append,
                    include_over=True,
                )
            )

        if mode in {
            "dantuo",
            "all",
        }:

            all_plans.extend(
                self._generate_dantuo_plans(
                    search_budget,
                    append,
                    include_over=True,
                )
            )

        if mode in {
            "mixed",
            "all",
        }:

            all_plans.extend(
                self._generate_mixed_plans(
                    search_budget,
                    append,
                    include_over=True,
                )
            )

        if not all_plans:

            return []

        distances = [
            abs(
                float(
                    plan["total_cost"]
                )
                -
                float(budget)
            )
            for plan in all_plans
        ]

        nearest_distance = min(
            distances
        )

        return [
            plan
            for plan in all_plans
            if abs(
                float(
                    plan["total_cost"]
                )
                -
                float(budget)
            )
            == nearest_distance
        ]

    # ============================================================
    # 单式预算结构
    # ============================================================

    def _generate_single_plans(
        self,
        budget: float,
        append: bool,
        include_over: bool = False,
    ) -> List[Dict[str, Any]]:

        price = (
            3.0
            if append
            else 2.0
        )

        max_count = int(
            float(budget)
            // price
        )

        if include_over:

            max_count += 5

        plans = []

        for count in range(
            1,
            max_count + 1,
        ):

            cost = (
                count * price
            )

            if not include_over:

                if cost > budget:
                    continue

            plans.append(
                {
                    "mode":
                        "single",

                    "combination_count":
                        count,

                    "single_count":
                        count,

                    "total_cost":
                        cost,

                    "append":
                        bool(append),

                    "unit_price":
                        price,

                    "metadata":
                        {
                            "type":
                                "single",

                            "single_count":
                                count,
                        },
                }
            )

        return plans

    # ============================================================
    # 胆拖预算结构
    # ============================================================

    def _generate_dantuo_plans(
        self,
        budget: float,
        append: bool,
        include_over: bool = False,
    ) -> List[Dict[str, Any]]:

        price = (
            3.0
            if append
            else 2.0
        )

        # --------------------------------------------------------
        # 枚举常见且合法的胆拖结构
        #
        # 前区：
        # 胆码 1~4
        # 拖码数量 >= 5-dan
        #
        # 后区：
        # 胆码 0~1
        # 拖码数量 >= 2-dan
        # --------------------------------------------------------

        plans = []

        max_cost = (
            float(budget)
        )

        if include_over:

            max_cost += max(
                20.0,
                float(budget) * 0.5,
            )

        for front_dan in range(
            1,
            5,
        ):

            min_front_tuo = (
                5 - front_dan
            )

            for front_tuo in range(
                min_front_tuo,
                13,
            ):

                front_combinations = (
                    self._combination(
                        front_tuo,
                        5 - front_dan,
                    )
                )

                if front_combinations <= 0:
                    continue

                for back_dan in range(
                    0,
                    2,
                ):

                    min_back_tuo = (
                        2 - back_dan
                    )

                    for back_tuo in range(
                        min_back_tuo,
                        8,
                    ):

                        back_combinations = (
                            self._combination(
                                back_tuo,
                                2 - back_dan,
                            )
                        )

                        combination_count = (
                            front_combinations
                            *
                            back_combinations
                        )

                        cost = (
                            combination_count
                            *
                            price
                        )

                        if (
                            cost <= 0
                        ):
                            continue

                        if (
                            not include_over
                            and
                            cost > max_cost
                        ):
                            continue

                        if (
                            include_over
                            and
                            cost > max_cost
                        ):
                            continue

                        # 再经过官方规则确认
                        try:

                            official = (
                                self.official_rules
                                .calculate_by_counts(
                                    mode="dantuo",

                                    front_dan_count=
                                        front_dan,

                                    front_tuo_count=
                                        front_tuo,

                                    back_dan_count=
                                        back_dan,

                                    back_tuo_count=
                                        back_tuo,

                                    append=append,
                                )
                            )

                        except (
                            TypeError,
                            ValueError,
                        ):

                            continue

                        plans.append(
                            {
                                "mode":
                                    "dantuo",

                                "combination_count":
                                    official.combination_count,

                                "total_cost":
                                    official.total_cost,

                                "append":
                                    bool(append),

                                "unit_price":
                                    official.price_per_bet,

                                "metadata":
                                    {
                                        "type":
                                            "dantuo",

                                        "front_dan_count":
                                            front_dan,

                                        "front_tuo_count":
                                            front_tuo,

                                        "back_dan_count":
                                            back_dan,

                                        "back_tuo_count":
                                            back_tuo,
                                    },
                            }
                        )

        return plans

    # ============================================================
    # 混合预算结构
    # ============================================================

    def _generate_mixed_plans(
        self,
        budget: float,
        append: bool,
        include_over: bool = False,
    ) -> List[Dict[str, Any]]:

        price = (
            3.0
            if append
            else 2.0
        )

        dantuo_plans = (
            self._generate_dantuo_plans(
                budget,
                append,
                include_over=True,
            )
        )

        plans = []

        for dantuo in dantuo_plans:

            dantuo_cost = float(
                dantuo[
                    "total_cost"
                ]
            )

            if dantuo_cost > (
                float(budget)
                +
                max(
                    30.0,
                    float(budget),
                )
            ):
                continue

            remaining = (
                float(budget)
                -
                dantuo_cost
            )

            if remaining < 0:

                if not include_over:
                    continue

                single_count = 0

            else:

                single_count = int(
                    remaining
                    //
                    price
                )

            # 至少包含1注单式，
            # 才是真正的混合方案。
            if single_count <= 0:

                continue

            total_cost = (
                dantuo_cost
                +
                single_count * price
            )

            if (
                not include_over
                and total_cost > budget
            ):
                continue

            plans.append(
                {
                    "mode":
                        "mixed",

                    "single_count":
                        single_count,

                    "single_cost":
                        (
                            single_count
                            * price
                        ),

                    "dantuo":
                        dantuo,

                    "total_cost":
                        total_cost,

                    "append":
                        bool(append),

                    "metadata":
                        {
                            "type":
                                "mixed",

                            "single_count":
                                single_count,

                            "dantuo_cost":
                                dantuo_cost,
                        },
                }
            )

        return plans

    # ============================================================
    # 候选号码
    # ============================================================

    def _get_candidates(
        self,
        history=None,
        candidates=None,
    ) -> List[Dict[str, Any]]:

        if candidates is not None:

            return self._normalize_candidates(
                candidates
            )

        generator = (
            self.candidate_generator
        )

        if generator is not None:

            methods = [
                "generate",
                "generate_candidates",
                "get_candidates",
            ]

            for method_name in methods:

                method = getattr(
                    generator,
                    method_name,
                    None,
                )

                if not callable(
                    method
                ):
                    continue

                try:

                    if history is not None:

                        result = method(
                            history
                        )

                    else:

                        result = method()

                except TypeError:

                    try:

                        result = method()

                    except Exception:

                        continue

                except Exception:

                    continue

                normalized = (
                    self._normalize_candidates(
                        result
                    )
                )

                if normalized:

                    return normalized

        return (
            self._generate_fallback_candidates()
        )

    # ============================================================
    # 候选标准化
    # ============================================================

    def _normalize_candidates(
        self,
        candidates,
    ) -> List[Dict[str, Any]]:

        if candidates is None:
            return []

        if isinstance(
            candidates,
            dict,
        ):

            candidates = [
                candidates
            ]

        result = []

        for item in candidates:

            if isinstance(
                item,
                dict,
            ):

                front = (
                    item.get("front")
                    or
                    item.get(
                        "front_numbers"
                    )
                    or
                    item.get(
                        "numbers"
                    )
                )

                back = (
                    item.get("back")
                    or
                    item.get(
                        "back_numbers"
                    )
                )

                # ------------------------------------------------
                # 单式候选
                # ------------------------------------------------

                if (
                    front is not None
                    and
                    back is not None
                ):

                    try:

                        front = sorted(
                            map(
                                int,
                                front,
                            )
                        )

                        back = sorted(
                            map(
                                int,
                                back,
                            )
                        )

                    except (
                        TypeError,
                        ValueError,
                    ):

                        continue

                    if not self._valid_single_numbers(
                        front,
                        back,
                    ):
                        continue

                    result.append(
                        {
                            **item,

                            "front":
                                front,

                            "back":
                                back,
                        }
                    )

                    continue

            # ----------------------------------------------------
            # tuple / list
            # ----------------------------------------------------

            if isinstance(
                item,
                (
                    list,
                    tuple,
                ),
            ):

                if len(item) != 2:
                    continue

                try:

                    front = sorted(
                        map(
                            int,
                            item[0],
                        )
                    )

                    back = sorted(
                        map(
                            int,
                            item[1],
                        )
                    )

                except (
                    TypeError,
                    ValueError,
                ):

                    continue

                if not self._valid_single_numbers(
                    front,
                    back,
                ):
                    continue

                result.append(
                    {
                        "front":
                            front,

                        "back":
                            back,
                    }
                )

        return result

    # ============================================================
    # 单式号码合法性
    # ============================================================

    def _valid_single_numbers(
        self,
        front,
        back,
    ) -> bool:

        if len(front) != 5:
            return False

        if len(back) != 2:
            return False

        if len(set(front)) != 5:
            return False

        if len(set(back)) != 2:
            return False

        if not all(
            1 <= n <= 35
            for n in front
        ):
            return False

        if not all(
            1 <= n <= 12
            for n in back
        ):
            return False

        return True

    # ============================================================
    # fallback
    # ============================================================

    def _generate_fallback_candidates(
        self,
        count: int = 100,
    ) -> List[Dict[str, Any]]:

        result = []

        for _ in range(
            count
        ):

            front = sorted(
                random.sample(
                    range(1, 36),
                    5,
                )
            )

            back = sorted(
                random.sample(
                    range(1, 13),
                    2,
                )
            )

            result.append(
                {
                    "front":
                        front,

                    "back":
                        back,
                }
            )

        return result

    # ============================================================
    # 根据预算方案生成推荐
    # ============================================================

    @staticmethod
    def _select_diverse_single_candidates(
        candidates,
        count,
        max_front_overlap=2,
    ):
        """按原评分顺序贪心选择前区重叠较小的单式候选。"""
        target = int(count)
        if target <= 0:
            return []

        initial_cap = int(max_front_overlap)
        if not 0 <= initial_cap <= 5:
            raise ValueError("max_front_overlap 必须在 0 到 5 之间")

        valid = []
        seen_tickets = set()

        for candidate in candidates or []:
            if not isinstance(candidate, dict):
                continue

            try:
                front = [int(n) for n in candidate["front"]]
                back = [int(n) for n in candidate["back"]]
            except (KeyError, TypeError, ValueError):
                continue

            if len(front) != 5 or len(set(front)) != 5:
                continue
            if any(n < 1 or n > 35 for n in front):
                continue
            if len(back) != 2 or len(set(back)) != 2:
                continue
            if any(n < 1 or n > 12 for n in back):
                continue

            front = sorted(front)
            back = sorted(back)
            ticket_key = (tuple(front), tuple(back))

            if ticket_key in seen_tickets:
                continue

            seen_tickets.add(ticket_key)
            item = dict(candidate)
            item["front"] = front
            item["back"] = back
            valid.append(item)

        # 先严格控制重叠；如果候选不足，再逐级放宽。
        for cap in range(initial_cap, 6):
            chosen = []
            chosen_fronts = []

            for candidate in valid:
                current_front = set(candidate["front"])

                if any(
                    len(current_front & previous_front) > cap
                    for previous_front in chosen_fronts
                ):
                    continue

                chosen.append(candidate)
                chosen_fronts.append(current_front)

                if len(chosen) >= target:
                    return chosen

        # 如果唯一合法候选本身不足目标注数，只返回实际可用候选。
        return valid[:target]

    def _build_recommendations_for_plan(
        self,
        plan,
        candidate_pool,
        top_n,
        history=None,
    ) -> List[Dict[str, Any]]:

        mode = plan.get(
            "mode",
            "single",
        )

        if mode == "single":

            count = int(
                plan.get(
                    "combination_count",
                    1,
                )
            )

            selected = (
                self._score_and_select(
                    candidate_pool,
                    count,
                    history,
                )
            )

            return [
                self._make_single_result(
                    candidate,
                    plan,
                )
                for candidate in selected
            ]

        if mode == "dantuo":

            return (
                self._build_dantuo_results(
                    plan,
                    candidate_pool,
                    history,
                    top_n=top_n,
                )
            )

        if mode == "mixed":

            return (
                self._build_mixed_results(
                    plan,
                    candidate_pool,
                    history,
                )
            )

        return []

    # ============================================================
    # 单式
    # ============================================================

    def _make_single_result(
        self,
        candidate,
        plan,
    ) -> Dict[str, Any]:

        return {
            "mode":
                "single",

            "front":
                list(
                    candidate["front"]
                ),

            "back":
                list(
                    candidate["back"]
                ),

            "append":
                plan.get(
                    "append",
                    False,
                ),

            "combination_count":
                1,

            "plan_combination_count":
                plan.get(
                    "combination_count",
                    1,
                ),

            "cost":
                plan.get(
                    "unit_price",
                    2.0,
                ),

            "plan_total_cost":
                plan.get(
                    "total_cost",
                    0.0,
                ),

            "score":
                candidate.get(
                    "score",
                    0.0,
                ),

            "final_score":
                candidate.get(
                    "final_score",
                    candidate.get("score", 0.0),
                ),

            "final_score":
                candidate.get(
                    "final_score",
                    candidate.get("score", 0.0),
                ),

            "model_scores":
                candidate.get(
                    "model_scores",
                    {},
                ),

            "metadata":
                plan.get(
                    "metadata",
                    {},
                ),
        }

    # ============================================================
    # 胆拖
    # ============================================================

    def _build_dantuo_results(
        self,
        plan,
        candidate_pool,
        history=None,
        top_n=10,
    ) -> List[Dict[str, Any]]:
        """
        V5.3.4 胆拖方案生成。

        旧逻辑的问题：
            只拿 1 个最高分 5+2 候选，
            再机械切成 dan / tuo，
            所以无论 TOP N 设多少，
            单个预算结构最多只会得到 1 个胆拖方案。

        新逻辑：
            1. 先对候选池进行综合评分；
            2. 从候选池统计前/后区号码的模型强度；
            3. 以不同高分候选作为锚点，构造多组 dan / tuo；
            4. 使用官方规则重新核验注数与金额；
            5. 以“锚点候选评分 + 号码强度 + 预算利用度”排序；
            6. 输出可去重的 TOP N 胆拖方案。

        注意：
            不引入随机数，不改变官方胆拖计价规则。
        """

        metadata = plan.get(
            "metadata",
            {},
        )

        front_dan_count = int(
            metadata.get(
                "front_dan_count",
                1,
            )
        )

        front_tuo_count = int(
            metadata.get(
                "front_tuo_count",
                4,
            )
        )

        back_dan_count = int(
            metadata.get(
                "back_dan_count",
                0,
            )
        )

        back_tuo_count = int(
            metadata.get(
                "back_tuo_count",
                2,
            )
        )

        if not (
            1 <= front_dan_count < 5
            and front_tuo_count >= 5 - front_dan_count
        ):
            return []

        if not (
            0 <= back_dan_count < 2
            and back_tuo_count >= 2 - back_dan_count
        ):
            return []

        if not candidate_pool:
            return []

        try:
            scored_candidates = self._score_and_select(
                candidate_pool,
                len(candidate_pool),
                history,
            )
        except Exception:
            scored_candidates = list(candidate_pool)

        if not scored_candidates:
            return []

        # --------------------------------------------------------
        # 号码强度：由候选池已有综合模型评分反推号码贡献
        # --------------------------------------------------------

        front_strength = {}
        front_count = {}
        back_strength = {}
        back_count = {}

        for candidate in scored_candidates:
            try:
                candidate_score = float(
                    candidate.get("score", 0.0)
                )
            except (TypeError, ValueError):
                candidate_score = 0.0

            try:
                front_numbers = sorted({
                    int(x)
                    for x in candidate.get("front", [])
                })
            except (TypeError, ValueError):
                front_numbers = []

            try:
                back_numbers = sorted({
                    int(x)
                    for x in candidate.get("back", [])
                })
            except (TypeError, ValueError):
                back_numbers = []

            for number in front_numbers:
                front_strength[number] = (
                    front_strength.get(number, 0.0)
                    + candidate_score
                )
                front_count[number] = (
                    front_count.get(number, 0)
                    + 1
                )

            for number in back_numbers:
                back_strength[number] = (
                    back_strength.get(number, 0.0)
                    + candidate_score
                )
                back_count[number] = (
                    back_count.get(number, 0)
                    + 1
                )

        for number in list(front_strength):
            count = front_count.get(number, 1)
            front_strength[number] = (
                front_strength[number] / count
            )

        for number in list(back_strength):
            count = back_count.get(number, 1)
            back_strength[number] = (
                back_strength[number] / count
            )

        front_rank = sorted(
            front_strength.keys(),
            key=lambda number: (
                front_strength.get(number, 0.0),
                int(number),
            ),
            reverse=True,
        )

        back_rank = sorted(
            back_strength.keys(),
            key=lambda number: (
                back_strength.get(number, 0.0),
                int(number),
            ),
            reverse=True,
        )

        # 候选池数量有限时，补齐至完整合法号码范围，
        # 但补入号码的基础强度明确为0，不覆盖已有模型结果。
        for number in range(1, 36):
            if number not in front_strength:
                front_strength[number] = 0.0
                front_rank.append(number)

        for number in range(1, 13):
            if number not in back_strength:
                back_strength[number] = 0.0
                back_rank.append(number)

        # --------------------------------------------------------
        # 构造 TOP N 胆拖方案
        # --------------------------------------------------------

        results = []
        seen = set()
        target = max(1, int(top_n))

        # 不需要遍历全部10000候选；
        # 取一个足够大的确定性窗口保证 TOP N 有足够变体。
        anchor_limit = min(
            len(scored_candidates),
            max(target * 6, 30),
        )

        for index, candidate in enumerate(
            scored_candidates[:anchor_limit]
        ):

            try:
                anchor_front = sorted({
                    int(x)
                    for x in candidate.get("front", [])
                })
            except (TypeError, ValueError):
                anchor_front = []

            try:
                anchor_back = sorted({
                    int(x)
                    for x in candidate.get("back", [])
                })
            except (TypeError, ValueError):
                anchor_back = []

            if len(anchor_front) < 5 or len(anchor_back) < 2:
                continue

            # --------------------
            # 前区胆码
            # --------------------

            anchor_front_order = sorted(
                anchor_front,
                key=lambda number: (
                    front_strength.get(number, 0.0),
                    int(number),
                ),
                reverse=True,
            )

            # 利用锚点索引做确定性轮换，
            # 避免所有方案永远使用完全相同的胆码。
            shift_front = (
                index
                % max(1, len(anchor_front_order))
            )

            front_dan = []
            for offset in range(
                len(anchor_front_order)
            ):
                number = anchor_front_order[
                    (shift_front + offset)
                    % len(anchor_front_order)
                ]
                if number not in front_dan:
                    front_dan.append(number)
                if len(front_dan) >= front_dan_count:
                    break

            if len(front_dan) != front_dan_count:
                continue

            # --------------------
            # 前区拖码
            # --------------------

            front_tuo = []

            ordered_front_pool = []
            ordered_front_pool.extend(
                [
                    number
                    for number in anchor_front_order
                    if number not in front_dan
                ]
            )
            ordered_front_pool.extend(
                [
                    number
                    for number in front_rank
                    if number not in front_dan
                ]
            )

            for number in ordered_front_pool:
                if number in front_dan:
                    continue
                if number in front_tuo:
                    continue
                front_tuo.append(number)
                if len(front_tuo) >= front_tuo_count:
                    break

            if len(front_tuo) != front_tuo_count:
                continue

            # --------------------
            # 后区胆码
            # --------------------

            back_dan = []
            if back_dan_count:

                anchor_back_order = sorted(
                    anchor_back,
                    key=lambda number: (
                        back_strength.get(number, 0.0),
                        int(number),
                    ),
                    reverse=True,
                )

                shift_back = (
                    index
                    % max(1, len(anchor_back_order))
                )

                for offset in range(
                    len(anchor_back_order)
                ):
                    number = anchor_back_order[
                        (shift_back + offset)
                        % len(anchor_back_order)
                    ]
                    if number not in back_dan:
                        back_dan.append(number)
                    if len(back_dan) >= back_dan_count:
                        break

            if len(back_dan) != back_dan_count:
                continue

            # --------------------
            # 后区拖码
            # --------------------

            back_tuo = []
            ordered_back_pool = []
            ordered_back_pool.extend(
                [
                    number
                    for number in anchor_back
                    if number not in back_dan
                ]
            )
            ordered_back_pool.extend(
                [
                    number
                    for number in back_rank
                    if number not in back_dan
                ]
            )

            for number in ordered_back_pool:
                if number in back_dan:
                    continue
                if number in back_tuo:
                    continue
                back_tuo.append(number)
                if len(back_tuo) >= back_tuo_count:
                    break

            if len(back_tuo) != back_tuo_count:
                continue

            # ----------------------------------------------------
            # 官方规则终审
            # ----------------------------------------------------

            try:
                official = (
                    self.official_rules
                    .calculate_dantuo(
                        front_dan=front_dan,
                        front_tuo=front_tuo,
                        back_dan=back_dan,
                        back_tuo=back_tuo,
                        append=plan.get(
                            "append",
                            False,
                        ),
                    )
                )
            except (
                TypeError,
                ValueError,
            ):
                continue

            # ----------------------------------------------------
            # 方案评分
            # ----------------------------------------------------

            selected_front = (
                front_dan
                +
                front_tuo
            )
            selected_back = (
                back_dan
                +
                back_tuo
            )

            front_scores = [
                front_strength.get(
                    number,
                    0.0,
                )
                for number in selected_front
            ]
            back_scores = [
                back_strength.get(
                    number,
                    0.0,
                )
                for number in selected_back
            ]

            number_scores = (
                front_scores
                +
                back_scores
            )

            if number_scores:
                number_strength_score = (
                    sum(number_scores)
                    /
                    len(number_scores)
                )
            else:
                number_strength_score = 0.0

            try:
                anchor_score = float(
                    candidate.get(
                        "score",
                        0.0,
                    )
                )
            except (TypeError, ValueError):
                anchor_score = 0.0

            try:
                target_budget = float(
                    plan.get(
                        "total_cost",
                        0.0,
                    )
                )
            except (TypeError, ValueError):
                target_budget = 0.0

            # 预算越接近当前请求预算，结构利用率越高。
            # 本层不突破已经由预算结构确定的金额边界。
            try:
                request_budget = float(
                    getattr(
                        self,
                        "_score_context",
                        {},
                    ).get(
                        "budget",
                        target_budget,
                    )
                )
            except (TypeError, ValueError, AttributeError):
                request_budget = target_budget

            if request_budget <= 0:
                utilization_bonus = 0.0
            else:
                utilization_ratio = min(
                    1.0,
                    max(
                        0.0,
                        target_budget / request_budget,
                    ),
                )
                utilization_bonus = (
                    utilization_ratio * 5.0
                )

            final_score = (
                anchor_score * 0.55
                +
                number_strength_score * 0.40
                +
                utilization_bonus
            )

            structure_key = (
                tuple(sorted(front_dan)),
                tuple(sorted(front_tuo)),
                tuple(sorted(back_dan)),
                tuple(sorted(back_tuo)),
            )

            if structure_key in seen:
                continue

            seen.add(structure_key)

            model_scores = {}
            source_scores = candidate.get(
                "model_scores",
                {},
            )
            if isinstance(source_scores, dict):
                model_scores.update(
                    source_scores
                )

            model_scores.update(
                {
                    "dantuo_number_strength": round(
                        number_strength_score,
                        6,
                    ),
                    "dantuo_anchor_score": round(
                        anchor_score,
                        6,
                    ),
                    "dantuo_utilization_bonus": round(
                        utilization_bonus,
                        6,
                    ),
                }
            )

            results.append(
                {
                    "mode": "dantuo",
                    "front_dan": front_dan,
                    "front_tuo": front_tuo,
                    "back_dan": back_dan,
                    "back_tuo": back_tuo,
                    "append": bool(
                        plan.get(
                            "append",
                            False,
                        )
                    ),
                    "combination_count": (
                        official.combination_count
                    ),
                    "cost": (
                        official.total_cost
                    ),
                    "score": round(
                        final_score,
                        6,
                    ),
                    "model_scores": model_scores,
                    "metadata": {
                        **metadata,
                        "official": official.to_dict(),
                        "generator_version": "5.3.4",
                        "generation_method": (
                            "model_ranked_dantuo"
                        ),
                    },
                }
            )

            if len(results) >= target * 3:
                break

        results.sort(
            key=lambda item: float(
                item.get(
                    "score",
                    0.0,
                )
            ),
            reverse=True,
        )

        return results[:target]

    # ============================================================
    # 混合
    # ============================================================

    def _build_mixed_results(
        self,
        plan,
        candidate_pool,
        history=None,
    ) -> List[Dict[str, Any]]:

        single_count = int(
            plan.get(
                "single_count",
                0,
            )
        )

        dantuo_plan = plan.get(
            "dantuo"
        )

        if not dantuo_plan:
            return []

        # --------------------------------------------------------
        # 单式候选
        # --------------------------------------------------------

        selected = (
            self._score_and_select(
                candidate_pool,
                max(
                    single_count,
                    1,
                ),
                history,
            )
        )

        if not selected:
            return []

        single_results = []

        for candidate in selected:

            single_results.append(
                self._make_single_result(
                    candidate,
                    {
                        "append":
                            plan.get(
                                "append",
                                False,
                            ),

                        "unit_price":
                            (
                                3.0
                                if plan.get(
                                    "append",
                                    False,
                                )
                                else 2.0
                            ),

                        "total_cost":
                            plan.get(
                                "single_cost",
                                0.0,
                            ),

                        "metadata":
                            {
                                "type":
                                    "mixed_single"
                            },
                    },
                )
            )

        # --------------------------------------------------------
        # 胆拖
        # --------------------------------------------------------

        dantuo_results = (
            self._build_dantuo_results(
                dantuo_plan,
                candidate_pool,
                history,
            )
        )

        if not dantuo_results:
            return []

        # --------------------------------------------------------
        # 总评分
        # --------------------------------------------------------

        group_score = (
            self._calculate_group_score(
                single_results
                +
                dantuo_results
            )
        )

        return [
            {
                "mode":
                    "mixed",

                "single":
                    single_results,

                "dantuo":
                    dantuo_results,

                "append":
                    bool(
                        plan.get(
                            "append",
                            False,
                        )
                    ),

                "total_cost":
                    plan.get(
                        "total_cost",
                        0.0,
                    ),

                "score":
                    group_score,

                "metadata":
                    plan.get(
                        "metadata",
                        {},
                    ),
            }
        ]

    # ============================================================
    # 评分
    # ============================================================

    def _score_and_select(
        self,
        candidates,
        count,
        history=None,
    ) -> List[Dict[str, Any]]:

        if not candidates:
            return []

        scored = []

        for candidate in candidates:

            item = dict(
                candidate
            )

            score = (
                self._score_candidate(
                    item,
                    history,
                )
            )

            item[
                "score"
            ] = score

            scored.append(
                item
            )

        scored.sort(
            key=lambda item:
                float(
                    item.get(
                        "final_score",
                        item.get("score", 0.0),
                    )
                    if item.get("final_score") is not None
                    else item.get("score", 0.0)
                ),
            reverse=True,
        )

        count = max(
            1,
            int(count),
        )

        return scored[
            :count
        ]

    # ============================================================
    # 候选评分
    # ============================================================

    def _score_candidate(
        self,
        candidate,
        history=None,
    ) -> float:
        """
        ????????

        ??????????????
        ?????????????? FinalScorer
        ???? FusionScoreEngine?
        """

        import math

        existing_score = None

        # ????????????
        # ?????? 0.0 ?????????????????
        if isinstance(candidate, dict) and "score" in candidate:
            try:
                value = float(candidate["score"])
                if math.isfinite(value):
                    existing_score = value
                    if value != 0.0:
                        return value
            except (TypeError, ValueError):
                pass

        # --------------------------------------------------------
        # 1. ???? FinalScorer
        # --------------------------------------------------------
        scorer = getattr(self, "final_scorer", None)

        if scorer is not None:
            for method_name in (
                "score",
                "calculate_score",
                "predict",
            ):
                method = getattr(scorer, method_name, None)
                if not callable(method):
                    continue

                try:
                    value = method(candidate)
                except TypeError:
                    try:
                        value = method(candidate, history)
                    except Exception:
                        continue
                except Exception:
                    continue

                values = []
                if isinstance(value, dict):
                    for key in ("score", "final_score", "total_score"):
                        if key in value:
                            values.append(value[key])
                else:
                    values.append(value)

                for raw_score in values:
                    try:
                        score = float(raw_score)
                    except (TypeError, ValueError):
                        continue

                    if not math.isfinite(score):
                        continue

                    existing_score = score

                    if score != 0.0:
                        candidate["final_score"] = score
                        return score

        # --------------------------------------------------------
        # 2. ???? FusionScoreEngine
        # --------------------------------------------------------
        fusion_scorer = getattr(self, "fusion_score_engine", None)
        score_method = getattr(fusion_scorer, "score", None)

        if callable(score_method):
            request_context = getattr(self, "_score_context", {})
            if not isinstance(request_context, dict):
                request_context = {}

            # recommend() ?????????? context ????
            scoring_context = request_context.get(
                "context",
                request_context,
            )
            if not isinstance(scoring_context, dict):
                scoring_context = {}

            try:
                result = score_method(
                    candidate,
                    context=scoring_context,
                )
            except TypeError:
                try:
                    result = score_method(candidate)
                except Exception:
                    result = None
            except Exception:
                result = None

            if isinstance(result, dict):
                raw_score = result.get("final_score")
                if raw_score is None:
                    raw_score = result.get("score")

                try:
                    score = float(raw_score)
                except (TypeError, ValueError):
                    score = None

                if score is not None and math.isfinite(score):
                    candidate["final_score"] = score
                    candidate["score"] = score

                    model_scores = result.get("model_scores")
                    if isinstance(model_scores, dict):
                        candidate["model_scores"] = model_scores

                    if score != 0.0:
                        return score

                    existing_score = score

        # ??????????????????????
        # ?????????????????
        if existing_score is not None:
            return existing_score

        return 0.0

    def _calculate_group_score(
        self,
        results,
    ) -> float:

        if not results:
            return 0.0

        scores = []

        for item in results:

            try:

                scores.append(
                    float(
                        item.get(
                            "score",
                            0.0,
                        )
                    )
                )

            except (
                TypeError,
                ValueError,
            ):

                continue

        if not scores:
            return 0.0

        return (
            sum(scores)
            /
            len(scores)
        )

    # ============================================================
    # 方案KEY
    # ============================================================

    def _plan_key(
        self,
        plan,
    ):

        mode = plan.get(
            "mode"
        )

        if mode == "single":

            return (
                "single",
                int(
                    plan.get(
                        "combination_count",
                        0,
                    )
                ),
                bool(
                    plan.get(
                        "append",
                        False,
                    )
                ),
            )

        if mode == "dantuo":

            metadata = plan.get(
                "metadata",
                {},
            )

            return (
                "dantuo",

                metadata.get(
                    "front_dan_count",
                    0,
                ),

                metadata.get(
                    "front_tuo_count",
                    0,
                ),

                metadata.get(
                    "back_dan_count",
                    0,
                ),

                metadata.get(
                    "back_tuo_count",
                    0,
                ),

                bool(
                    plan.get(
                        "append",
                        False,
                    )
                ),
            )

        if mode == "mixed":

            dantuo = plan.get(
                "dantuo",
                {},
            )

            return (
                "mixed",

                int(
                    plan.get(
                        "single_count",
                        0,
                    )
                ),

                self._plan_key(
                    dantuo
                ),
            )

        return str(
            plan
        )

    # ============================================================
    # Runner 兼容
    # ============================================================

    def run(
        self,
        budget=20,
        append=False,
        mode="single",
        top_n=10,
        candidates=None,
        **kwargs,
    ) -> Dict[str, Any]:
        return self.recommend(
            budget=budget,
            append=append,
            mode=mode,
            top_n=top_n,
            candidates=candidates,
            **kwargs,
        )

    # ============================================================
    # Info 兼容
    # ============================================================

    def info(self) -> Dict[str, Any]:
        return {
            "version": self.VERSION,
            "name": "RecommendationEngine",
            "smart_recommend": self.smart_recommend is not None,
            "scheme_generator": self.scheme_generator is not None,
            "budget_optimizer": self.budget_optimizer is not None,
            "candidate_generator": self.candidate_generator is not None,
            "final_scorer": self.final_scorer is not None,
            "model_fusion_engine": self.model_fusion_engine is not None,
            "probability_engine": self.probability_engine is not None,
            "fusion_score_engine": self.fusion_score_engine is not None,
            "legacy_mode": self._legacy_mode,
        }


    # ============================================================
    # 组合数
    # ============================================================

    @staticmethod
    def _combination(
        n,
        r,
    ):

        if n < 0:
            return 0

        if r < 0:
            return 0

        if r > n:
            return 0

        from math import comb

        return comb(
            n,
            r,
        )
