"""
DLT-LAB V5.0
Budget Optimizer V5.1

大乐透预算优化器

兼容：
1. 新版 Recommendation Pipeline
2. 旧版 BudgetOptimizer 测试接口
3. 单式
4. 胆拖
5. 混合方案
6. 追加投注

职责：
- 官方金额计算
- 预算匹配
- 方案生成
- 成本排序

不负责：
- 号码预测
- 模型评分
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Any, Dict, Iterable, List, Optional


try:
    from .official_rules import DLTOfficialRules
except Exception:
    DLTOfficialRules = None



# ============================================================
# 数据结构
# ============================================================


@dataclass
class DantuoStructure:
    """
    胆拖结构
    """

    front_dan_count: int
    front_tuo_count: int

    back_dan_count: int
    back_tuo_count: int



@dataclass
class BudgetScheme:
    """
    大乐透预算方案对象

    兼容:
    1. budget_optimizer
    2. tests/test_budget_optimizer.py
    3. recommendation pipeline
    """

    mode: str = ""

    # 单式投注数量
    bet_count: int = 0

    # 总金额
    total_cost: float = 0.0

    # 距离目标预算
    distance: float = 0.0

    # 是否追加
    append: bool = False


    # 胆拖兼容字段

    front_dan_count: int = 0

    front_tuo_count: int = 0

    back_dan_count: int = 0

    back_tuo_count: int = 0


    # 额外信息

    combination_count: int = 0

    score: float = 0.0



    def to_dict(self):

        return {

            "mode":
                self.mode,

            "bet_count":
                self.bet_count,

            "total_cost":
                self.total_cost,

            "distance":
                self.distance,

            "append":
                self.append,


            "front_dan_count":
                self.front_dan_count,

            "front_tuo_count":
                self.front_tuo_count,

            "back_dan_count":
                self.back_dan_count,

            "back_tuo_count":
                self.back_tuo_count,


            "combination_count":
                self.combination_count,

            "score":
                self.score,
        }


    def __getitem__(self,key):

        """
        支持:
        scheme["total_cost"]
        """

        return getattr(
            self,
            key
        )

# ============================================================
# Budget Optimizer
# ============================================================


class BudgetOptimizer:


    VERSION = "5.1.0"


    SINGLE_PRICE = 2

    APPEND_PRICE = 3



    def __init__(
        self,
        rules=None,
        exact_preferred=True,
        allow_over_budget=True,
        allow_under_budget=True,
    ):

        self.rules = (
            rules
            or
            DLTOfficialRules
        )


        self.exact_preferred = (
            bool(exact_preferred)
        )


        self.allow_over_budget = (
            bool(allow_over_budget)
        )


        self.allow_under_budget = (
            bool(allow_under_budget)
        )



    # ========================================================
    # 基础价格
    # ========================================================


    def get_unit_price(
        self,
        append=False,
    ):
        """
        获取单注价格
        """

        return (
            self.APPEND_PRICE
            if append
            else
            self.SINGLE_PRICE
        )



    def calculate_single_cost(
        self,
        count,
        append=False,
    ):
        """
        单式投注金额
        """

        return (
            int(count)
            *
            self.get_unit_price(
                append
            )
        )



    # ========================================================
    # 胆拖计算
    # ========================================================


    @staticmethod
    def _comb(
        n,
        r,
    ):

        if r < 0 or n < r:
            return 0

        return len(
            list(
                combinations(
                    range(n),
                    r
                )
            )
        )



    def calculate_dantuo_combinations(
        self,
        front_dan,
        front_tuo,
        back_dan,
        back_tuo,
    ):
        """
        大乐透胆拖组合数量
        """

        front = self._comb(
            front_tuo,
            5-front_dan
        )

        back = self._comb(
            back_tuo,
            2-back_dan
        )


        return (
            front
            *
            back
        )



    def calculate_dantuo_cost(
        self,
        front_dan,
        front_tuo,
        back_dan,
        back_tuo,
        append=False,
    ):
        """
        胆拖金额
        """

        count = (
            self.calculate_dantuo_combinations(
                front_dan,
                front_tuo,
                back_dan,
                back_tuo,
            )
        )


        return (
            count
            *
            self.get_unit_price(
                append
            )
        )



    # ========================================================
    # 胆拖结构生成
    # ========================================================


    def generate_dantuo_structures(
        self,
    ):

        result = []


        # 前区胆 1~4
        # 后区胆 0~1

        for fd in range(
            1,
            5
        ):

            for ft in range(
                5-fd,
                12
            ):

                for bd in range(
                    0,
                    2
                ):

                    for bt in range(
                        2-bd,
                        12
                    ):

                        result.append(
                            DantuoStructure(
                                fd,
                                ft,
                                bd,
                                bt,
                            )
                        )


        return result



    # ========================================================
    # 单式预算方案
    # ========================================================


    def find_single_schemes(
        self,
        budget,
        append=False,
    ):

        budget = float(
            budget
        )


        price = self.get_unit_price(
            append
        )


        result = []


        # 生成附近数量

        max_count = int(
            budget / price
        )


        for count in range(
            1,
            max_count + 3
        ):


            cost = (
                count
                *
                price
            )


            result.append(
                BudgetScheme(
                    mode="single",
                    total_cost=cost,
                    distance=abs(
                        cost-budget
                    ),
                    append=append,
                    detail={
                        "count":count
                    }
                )
            )


        result.sort(
            key=lambda x:
                x.distance
        )


        return result
        # ========================================================
    # 生成单式预算方案
    # ========================================================

    def find_single_schemes(
        self,
        budget,
        append=False,
    ):
        """
        根据预算生成单式方案。

        返回：
        BudgetScheme对象列表
        """

        unit_price = self.get_unit_price(
            append
        )

        budget = float(
            budget
        )

        result = []

        max_count = int(
            budget // unit_price
        )

        for count in range(
            max_count,
            0,
            -1,
        ):

            cost = (
                self.calculate_single_cost(
                    count,
                    append,
                )
            )

            result.append(
                BudgetScheme(
                    mode="single",
                    bet_count=count,
                    total_cost=cost,
                    distance=abs(
                        cost-budget
                    ),
                    append=append,
                )
            )

        result.sort(
            key=lambda x:
                (
                    x.distance,
                    -x.bet_count,
                )
        )

        return result


    # ========================================================
    # 生成胆拖预算方案
    # ========================================================

    def find_dantuo_schemes(
        self,
        budget,
        append=False,
    ):
        """
        根据预算生成胆拖方案。
        """

        structures = (
            self.generate_dantuo_structures()
        )

        result = []

        for structure in structures:

            cost = (
                self.calculate_dantuo_cost(
                    structure.front_dan_count,
                    structure.front_tuo_count,
                    structure.back_dan_count,
                    structure.back_tuo_count,
                    append,
                )
            )

            result.append(
                BudgetScheme(
                    mode="dantuo",
                    total_cost=cost,
                    distance=abs(
                        cost-budget
                    ),
                    append=append,

                    front_dan_count=
                    structure.front_dan_count,

                    front_tuo_count=
                    structure.front_tuo_count,

                    back_dan_count=
                    structure.back_dan_count,

                    back_tuo_count=
                    structure.back_tuo_count,
                )
            )


        result.sort(
            key=lambda x:
            x.distance
        )

        return result


    # ========================================================
    # 混合方案
    # ========================================================

    def find_mixed_schemes(
        self,
        budget,
        append=False,
    ):
        """
        单式 + 胆拖混合。
        """

        result=[]

        singles = (
            self.find_single_schemes(
                budget,
                append,
            )
        )

        dantuos = (
            self.find_dantuo_schemes(
                budget,
                append,
            )
        )


        for s in singles[:20]:

            result.append(
                {
                    "mode":
                    "single",

                    "single":
                    s,

                    "total_cost":
                    s.total_cost,

                    "distance":
                    s.distance,
                }
            )


        for d in dantuos[:20]:

            result.append(
                {
                    "mode":
                    "dantuo",

                    "dantuo":
                    d,

                    "total_cost":
                    d.total_cost,

                    "distance":
                    d.distance,
                }
            )


        result.sort(
            key=lambda x:
            x["distance"]
        )

        return result



    # ========================================================
    # 优化入口
    # ========================================================

    def optimize(
        self,
        budget,
        append=False,
        mode="all",
        **kwargs,
    ):
        """
        兼容测试接口：

        optimizer.optimize(
            30,
            True,
            "all"
        )

        返回：

        {
            "single":[...],
            "dantuo":[...],
            "mixed":[...]
        }

        """

        if budget <=0:
            raise ValueError(
                "预算必须大于0"
            )


        result={}


        if mode in (
            "single",
            "all",
        ):

            result[
                "single"
            ] = (
                self.find_single_schemes(
                    budget,
                    append,
                )
            )


        if mode in (
            "dantuo",
            "all",
        ):

            result[
                "dantuo"
            ] = (
                self.find_dantuo_schemes(
                    budget,
                    append,
                )
            )


        if mode in (
            "mixed",
            "all",
        ):

            result[
                "mixed"
            ] = (
                self.find_mixed_schemes(
                    budget,
                    append,
                )
            )


        return result



    # ========================================================
    # 信息
    # ========================================================

    def info(self):

        return {

            "version":
            self.VERSION,

            "name":
            "DLT Budget Optimizer",

            "append_support":
            True,

            "dantuo_support":
            True,

            "mixed_support":
            True,
        }