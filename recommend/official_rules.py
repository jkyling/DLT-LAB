"""
DLT-LAB V5.0
大乐透官方投注规则计算模块

职责：
1. 单式注数计算
2. 胆拖注数计算
3. 追加金额计算
4. 总投注金额计算
5. 方案结构合法性检查
6. 提供预算优化层统一调用的规则接口

大乐透基本规则：
------------------------------------------------------------
前区：35选5
后区：12选2

单式：
5 + 2 = 1注

胆拖：
前区：
    d个胆码
    t个拖码
    d + t >= 5

后区：
    d个胆码
    t个拖码
    d + t >= 2

注数：
C(front_tuo, 5-front_dan)
×
C(back_tuo, 2-back_dan)

基础投注：
2元 / 注

追加：
基础投注 + 1元 / 注
即：
3元 / 注

注意：
本模块只负责“规则和金额”。
不负责：
- 号码预测
- 模型评分
- 概率计算
- 推荐排序
"""

from __future__ import annotations

from dataclasses import dataclass
from math import comb
from typing import Any, Dict, Iterable, List, Optional


# ============================================================
# 官方常量
# ============================================================

FRONT_MIN = 1
FRONT_MAX = 35
FRONT_PICK = 5

BACK_MIN = 1
BACK_MAX = 12
BACK_PICK = 2

BASE_PRICE_PER_BET = 2.0
ADDITIONAL_PRICE_PER_BET = 1.0


# ============================================================
# 数据结构
# ============================================================


@dataclass(frozen=True)
class DLTBetResult:
    """
    一个合法投注结构的计算结果。
    """

    mode: str

    front_dan_count: int
    front_tuo_count: int

    back_dan_count: int
    back_tuo_count: int

    combination_count: int

    price_per_bet: float
    total_cost: float

    append: bool

    def to_dict(self) -> Dict[str, Any]:

        return {
            "mode": self.mode,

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

            "price_per_bet":
                self.price_per_bet,

            "total_cost":
                self.total_cost,

            "append":
                self.append,
        }


# ============================================================
# 工具函数
# ============================================================


def combination(
    n: int,
    r: int,
) -> int:
    """
    计算组合数 C(n, r)。

    对非法组合返回0。
    """

    if not isinstance(
        n,
        int,
    ):
        raise TypeError(
            "n必须是整数"
        )

    if not isinstance(
        r,
        int,
    ):
        raise TypeError(
            "r必须是整数"
        )

    if n < 0:
        return 0

    if r < 0:
        return 0

    if r > n:
        return 0

    return comb(
        n,
        r,
    )


def normalize_numbers(
    numbers: Iterable[int],
    min_value: int,
    max_value: int,
    field_name: str,
) -> List[int]:
    """
    标准化并验证号码集合。
    """

    if numbers is None:
        return []

    try:
        values = list(
            numbers
        )
    except TypeError as exc:
        raise TypeError(
            f"{field_name}必须是可迭代对象"
        ) from exc

    if len(values) != len(
        set(values)
    ):
        raise ValueError(
            f"{field_name}不能包含重复号码"
        )

    result = []

    for value in values:

        if not isinstance(
            value,
            int,
        ):
            raise TypeError(
                f"{field_name}中的号码必须是整数"
            )

        if not (
            min_value
            <= value
            <= max_value
        ):
            raise ValueError(
                f"{field_name}号码必须在"
                f"{min_value}-{max_value}"
                f"之间"
            )

        result.append(
            value
        )

    return sorted(
        result
    )


# ============================================================
# 大乐透规则类
# ============================================================


class DLTOfficialRules:
    """
    大乐透官方投注规则。

    所有预算计算最终统一从这里走。
    """

    FRONT_MIN = FRONT_MIN
    FRONT_MAX = FRONT_MAX
    FRONT_PICK = FRONT_PICK

    BACK_MIN = BACK_MIN
    BACK_MAX = BACK_MAX
    BACK_PICK = BACK_PICK

    BASE_PRICE_PER_BET = (
        BASE_PRICE_PER_BET
    )

    ADDITIONAL_PRICE_PER_BET = (
        ADDITIONAL_PRICE_PER_BET
    )

    # ========================================================
    # 单式
    # ========================================================

    @classmethod
    def validate_single(
        cls,
        front: Iterable[int],
        back: Iterable[int],
    ) -> bool:
        """
        验证单式号码是否合法。
        """

        front_numbers = normalize_numbers(
            front,
            cls.FRONT_MIN,
            cls.FRONT_MAX,
            "前区",
        )

        back_numbers = normalize_numbers(
            back,
            cls.BACK_MIN,
            cls.BACK_MAX,
            "后区",
        )

        if len(front_numbers) != (
            cls.FRONT_PICK
        ):
            raise ValueError(
                "单式前区必须选择5个号码"
            )

        if len(back_numbers) != (
            cls.BACK_PICK
        ):
            raise ValueError(
                "单式后区必须选择2个号码"
            )

        return True

    @classmethod
    def calculate_single(
        cls,
        front: Iterable[int],
        back: Iterable[int],
        append: bool = False,
    ) -> DLTBetResult:
        """
        计算一组单式号码的投注金额。
        """

        cls.validate_single(
            front,
            back,
        )

        return cls.calculate_by_counts(
            mode="single",
            front_dan_count=0,
            front_tuo_count=cls.FRONT_PICK,
            back_dan_count=0,
            back_tuo_count=cls.BACK_PICK,
            append=append,
        )

    # ========================================================
    # 胆拖结构验证
    # ========================================================

    @classmethod
    def validate_dantuo_counts(
        cls,
        front_dan_count: int,
        front_tuo_count: int,
        back_dan_count: int,
        back_tuo_count: int,
    ) -> bool:
        """
        验证胆拖结构数量。
        """

        counts = {
            "front_dan_count":
                front_dan_count,

            "front_tuo_count":
                front_tuo_count,

            "back_dan_count":
                back_dan_count,

            "back_tuo_count":
                back_tuo_count,
        }

        for name, value in counts.items():

            if not isinstance(
                value,
                int,
            ):

                raise TypeError(
                    f"{name}必须是整数"
                )

            if value < 0:

                raise ValueError(
                    f"{name}不能小于0"
                )

        # 前区必须能够组成5个号码
        if (
            front_dan_count
            + front_tuo_count
            < cls.FRONT_PICK
        ):

            raise ValueError(
                "前区胆码+拖码不足5个"
            )

        # 前区胆码不能达到5个或以上，
        # 否则没有拖码参与组合。
        if front_dan_count >= (
            cls.FRONT_PICK
        ):

            raise ValueError(
                "前区胆码数量必须小于5"
            )

        # 后区
        if (
            back_dan_count
            + back_tuo_count
            < cls.BACK_PICK
        ):

            raise ValueError(
                "后区胆码+拖码不足2个"
            )

        # 后区胆码不能达到2个
        if back_dan_count >= (
            cls.BACK_PICK
        ):

            raise ValueError(
                "后区胆码数量必须小于2"
            )

        # 胆码本身至少需要合法
        if front_dan_count == 0:
            pass

        if back_dan_count == 0:
            pass

        return True

    # ========================================================
    # 胆拖号码验证
    # ========================================================

    @classmethod
    def validate_dantuo_numbers(
        cls,
        front_dan: Iterable[int],
        front_tuo: Iterable[int],
        back_dan: Iterable[int],
        back_tuo: Iterable[int],
    ) -> bool:
        """
        验证完整胆拖号码。
        """

        front_dan_numbers = normalize_numbers(
            front_dan,
            cls.FRONT_MIN,
            cls.FRONT_MAX,
            "前区胆码",
        )

        front_tuo_numbers = normalize_numbers(
            front_tuo,
            cls.FRONT_MIN,
            cls.FRONT_MAX,
            "前区拖码",
        )

        back_dan_numbers = normalize_numbers(
            back_dan,
            cls.BACK_MIN,
            cls.BACK_MAX,
            "后区胆码",
        )

        back_tuo_numbers = normalize_numbers(
            back_tuo,
            cls.BACK_MIN,
            cls.BACK_MAX,
            "后区拖码",
        )

        if set(
            front_dan_numbers
        ) & set(
            front_tuo_numbers
        ):

            raise ValueError(
                "前区胆码和拖码不能重复"
            )

        if set(
            back_dan_numbers
        ) & set(
            back_tuo_numbers
        ):

            raise ValueError(
                "后区胆码和拖码不能重复"
            )

        return cls.validate_dantuo_counts(
            front_dan_count=
                len(front_dan_numbers),

            front_tuo_count=
                len(front_tuo_numbers),

            back_dan_count=
                len(back_dan_numbers),

            back_tuo_count=
                len(back_tuo_numbers),
        )

    # ========================================================
    # 胆拖注数
    # ========================================================

    @classmethod
    def calculate_dantuo(
        cls,
        front_dan: Iterable[int],
        front_tuo: Iterable[int],
        back_dan: Iterable[int],
        back_tuo: Iterable[int],
        append: bool = False,
    ) -> DLTBetResult:
        """
        根据具体胆拖号码计算注数和金额。
        """

        cls.validate_dantuo_numbers(
            front_dan,
            front_tuo,
            back_dan,
            back_tuo,
        )

        return cls.calculate_by_counts(
            mode="dantuo",

            front_dan_count=
                len(list(front_dan)),

            front_tuo_count=
                len(list(front_tuo)),

            back_dan_count=
                len(list(back_dan)),

            back_tuo_count=
                len(list(back_tuo)),

            append=append,
        )

    # ========================================================
    # 按数量计算
    # ========================================================

    @classmethod
    def calculate_by_counts(
        cls,
        mode: str,
        front_dan_count: int,
        front_tuo_count: int,
        back_dan_count: int,
        back_tuo_count: int,
        append: bool = False,
    ) -> DLTBetResult:
        """
        只根据胆码/拖码数量计算注数和金额。

        胆拖公式：

        C(前区拖码数,
          5-前区胆码数)

        ×

        C(后区拖码数,
          2-后区胆码数)
        """

        mode = str(
            mode
        ).lower()

        if mode not in {
            "single",
            "dantuo",
        }:

            raise ValueError(
                "mode必须是single或dantuo"
            )

        cls.validate_dantuo_counts(
            front_dan_count,
            front_tuo_count,
            back_dan_count,
            back_tuo_count,
        )

        front_choose = (
            cls.FRONT_PICK
            -
            front_dan_count
        )

        back_choose = (
            cls.BACK_PICK
            -
            back_dan_count
        )

        front_combinations = combination(
            front_tuo_count,
            front_choose,
        )

        back_combinations = combination(
            back_tuo_count,
            back_choose,
        )

        combination_count = (
            front_combinations
            *
            back_combinations
        )

        if combination_count <= 0:

            raise ValueError(
                "无法形成有效投注组合"
            )

        price_per_bet = (
            cls.BASE_PRICE_PER_BET
            +
            (
                cls.ADDITIONAL_PRICE_PER_BET
                if append
                else 0.0
            )
        )

        total_cost = (
            combination_count
            *
            price_per_bet
        )

        return DLTBetResult(
            mode=mode,

            front_dan_count=
                front_dan_count,

            front_tuo_count=
                front_tuo_count,

            back_dan_count=
                back_dan_count,

            back_tuo_count=
                back_tuo_count,

            combination_count=
                combination_count,

            price_per_bet=
                price_per_bet,

            total_cost=
                total_cost,

            append=append,
        )

    # ========================================================
    # 通用金额
    # ========================================================

    @classmethod
    def calculate_cost(
        cls,
        combination_count: int,
        append: bool = False,
    ) -> float:
        """
        根据注数计算金额。
        """

        if not isinstance(
            combination_count,
            int,
        ):

            raise TypeError(
                "combination_count必须是整数"
            )

        if combination_count <= 0:

            raise ValueError(
                "combination_count必须大于0"
            )

        price = (
            cls.BASE_PRICE_PER_BET
            +
            (
                cls.ADDITIONAL_PRICE_PER_BET
                if append
                else 0.0
            )
        )

        return (
            combination_count
            * price
        )

    # ========================================================
    # 方案统一计算
    # ========================================================

    @classmethod
    def calculate_scheme(
        cls,
        scheme: Dict[str, Any],
        append: Optional[bool] = None,
    ) -> DLTBetResult:
        """
        根据方案字典自动判断单式/胆拖并计算。

        支持：

        单式：
        {
            "front": [...],
            "back": [...]
        }

        胆拖：
        {
            "front_dan": [...],
            "front_tuo": [...],
            "back_dan": [...],
            "back_tuo": [...]
        }
        """

        if not isinstance(
            scheme,
            dict,
        ):

            raise TypeError(
                "scheme必须是dict"
            )

        if append is None:

            append = bool(
                scheme.get(
                    "append",
                    False,
                )
            )

        # 胆拖
        if (
            "front_dan"
            in scheme
            or
            "front_tuo"
            in scheme
        ):

            return cls.calculate_dantuo(
                front_dan=
                    scheme.get(
                        "front_dan",
                        [],
                    ),

                front_tuo=
                    scheme.get(
                        "front_tuo",
                        [],
                    ),

                back_dan=
                    scheme.get(
                        "back_dan",
                        [],
                    ),

                back_tuo=
                    scheme.get(
                        "back_tuo",
                        [],
                    ),

                append=append,
            )

        # 单式
        return cls.calculate_single(
            front=
                scheme.get(
                    "front",
                    [],
                ),

            back=
                scheme.get(
                    "back",
                    [],
                ),

            append=append,
        )


# ============================================================
# 兼容接口
# ============================================================


OfficialRules = DLTOfficialRules


def calculate_single(
    front,
    back,
    append=False,
):

    return DLTOfficialRules.calculate_single(
        front,
        back,
        append,
    )


def calculate_dantuo(
    front_dan,
    front_tuo,
    back_dan,
    back_tuo,
    append=False,
):

    return DLTOfficialRules.calculate_dantuo(
        front_dan,
        front_tuo,
        back_dan,
        back_tuo,
        append,
    )


def calculate_scheme(
    scheme,
    append=None,
):

    return DLTOfficialRules.calculate_scheme(
        scheme,
        append,
    )