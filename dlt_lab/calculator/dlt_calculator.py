from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from dlt_lab.domain.betting_plan import BettingPlan
from recommend.official_rules import DLTOfficialRules


@dataclass(frozen=True)
class CalculationResult:
    """
    大乐透 V5.3 投注方案计算结果。

    budget：
        单式的预算输入。

    budget_remaining：
        单式使用预算后剩余金额。

    胆拖：
        budget 始终为 None，金额由投注结构计算得到。
    """

    mode: str
    scheme: str
    dantuo_type: Optional[str]

    append: bool

    front_combinations: int
    back_combinations: int
    notes: int

    base_amount: int
    append_amount: int
    total_amount: int

    budget: Optional[int] = None
    budget_remaining: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "mode": self.mode,
            "scheme": self.scheme,
            "dantuo_type": self.dantuo_type,
            "append": self.append,
            "front_combinations": self.front_combinations,
            "back_combinations": self.back_combinations,
            "notes": self.notes,
            "base_amount": self.base_amount,
            "append_amount": self.append_amount,
            "total_amount": self.total_amount,
            "budget": self.budget,
            "budget_remaining": self.budget_remaining,
        }


class DLTCalculator:
    """
    大乐透 V5.3 投注计算器。

    业务规则：

    单式：
        用户输入预算
        -> 计算能够购买的注数
        -> 得到实际金额

    胆拖：
        用户选择投注结构
        -> 计算组合注数
        -> 得到实际金额

    注意：
        胆拖不接受预算作为输入。
    """

    VERSION = "5.3.0"

    BASE_PRICE = 2
    APPEND_PRICE = 1

    def calculate(self, plan: BettingPlan) -> CalculationResult:
        if not isinstance(plan, BettingPlan):
            raise TypeError("plan 必须是 BettingPlan")

        if plan.mode == "single":
            return self._calculate_single(plan)

        return self._calculate_dantuo(plan)

    # =========================================================
    # 单式
    # =========================================================

    def _calculate_single(
        self,
        plan: BettingPlan,
    ) -> CalculationResult:

        if plan.budget is None:
            raise ValueError("单式必须设置预算")

        unit_price = (
            self.BASE_PRICE + self.APPEND_PRICE
            if plan.append
            else self.BASE_PRICE
        )

        notes = plan.budget // unit_price

        if notes <= 0:
            raise ValueError(
                f"预算不足以购买 1 注，当前单注价格为 {unit_price} 元"
            )

        total_amount = notes * unit_price

        base_amount = notes * self.BASE_PRICE

        append_amount = (
            notes * self.APPEND_PRICE
            if plan.append
            else 0
        )

        return CalculationResult(
            mode="single",
            scheme="5+2",
            dantuo_type=None,
            append=plan.append,
            front_combinations=1,
            back_combinations=1,
            notes=notes,
            base_amount=base_amount,
            append_amount=append_amount,
            total_amount=total_amount,
            budget=plan.budget,
            budget_remaining=plan.budget - total_amount,
        )

    # =========================================================
    # 胆拖
    # =========================================================

    def _calculate_dantuo(
        self,
        plan: BettingPlan,
    ) -> CalculationResult:

        # 这里暂时调用已经存在且已经经过现有测试验证的
        # DLTOfficialRules。
        #
        # 这样 V5.3 Calculator 不再复制第二套胆拖计算算法。
        official = DLTOfficialRules.calculate_by_counts(
            mode="dantuo",
            front_dan_count=plan.front_dan_count,
            front_tuo_count=plan.front_tuo_count,
            back_dan_count=plan.back_dan_count,
            back_tuo_count=plan.back_tuo_count,
            append=plan.append,
        )

        notes = int(official.combination_count)

        base_amount = notes * self.BASE_PRICE

        append_amount = (
            notes * self.APPEND_PRICE
            if plan.append
            else 0
        )

        total_amount = (
            base_amount + append_amount
        )

        # 官方规则对象中的 price_per_bet
        # 是当前方案的实际单注价格。
        # 这里仅作为一致性保护。
        expected_unit_price = (
            self.BASE_PRICE + self.APPEND_PRICE
            if plan.append
            else self.BASE_PRICE
        )

        actual_unit_price = float(
            official.price_per_bet
        )

        if actual_unit_price != expected_unit_price:
            raise ValueError(
                "Calculator 与 DLTOfficialRules 的单注价格不一致: "
                f"{actual_unit_price} != {expected_unit_price}"
            )

        if float(official.total_cost) != float(total_amount):
            raise ValueError(
                "Calculator 与 DLTOfficialRules 的总金额不一致: "
                f"{official.total_cost} != {total_amount}"
            )

        return CalculationResult(
            mode="dantuo",
            scheme=(
                f"前区 {plan.front_structure} / "
                f"后区 {plan.back_structure}"
            ),
            dantuo_type=plan.dantuo_type,
            append=plan.append,
            front_combinations=self._get_front_combinations(
                plan,
            ),
            back_combinations=self._get_back_combinations(
                plan,
            ),
            notes=notes,
            base_amount=base_amount,
            append_amount=append_amount,
            total_amount=total_amount,
            budget=None,
            budget_remaining=None,
        )

    @staticmethod
    def _combination(n: int, r: int) -> int:
        if n < 0 or r < 0 or r > n:
            return 0

        import math

        return math.comb(n, r)

    @classmethod
    def _get_front_combinations(
        cls,
        plan: BettingPlan,
    ) -> int:
        fd = plan.front_dan_count
        ft = plan.front_tuo_count

        if fd > 0:
            return cls._combination(
                ft,
                5 - fd,
            )

        return cls._combination(
            ft,
            5,
        )

    @classmethod
    def _get_back_combinations(
        cls,
        plan: BettingPlan,
    ) -> int:
        bd = plan.back_dan_count
        bt = plan.back_tuo_count

        if bd > 0:
            return cls._combination(
                bt,
                2 - bd,
            )

        return cls._combination(
            bt,
            2,
        )

    # =========================================================
    # 快捷接口
    # =========================================================

    def calculate_single_by_budget(
        self,
        budget: int,
        append: bool = False,
    ) -> CalculationResult:

        plan = BettingPlan.single(
            budget=budget,
            append=append,
        )

        return self.calculate(plan)

    def calculate_dantuo(
        self,
        front_dan_count: int,
        front_tuo_count: int,
        back_dan_count: int,
        back_tuo_count: int,
        append: bool = False,
    ) -> CalculationResult:

        plan = BettingPlan.dantuo(
            front_dan_count=front_dan_count,
            front_tuo_count=front_tuo_count,
            back_dan_count=back_dan_count,
            back_tuo_count=back_tuo_count,
            append=append,
        )

        return self.calculate(plan)