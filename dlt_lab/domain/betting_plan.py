from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional


BettingMode = Literal["single", "dantuo"]


@dataclass(frozen=True)
class BettingPlan:
    """
    DLT-LAB V5.3 投注方案。

    重要业务规则：
    1. 单式允许提前输入预算。
    2. 胆拖禁止提前输入预算，金额必须由投注结构计算得到。
    3. 本对象只描述“怎么买”，不包含实验室生成的实际号码。
    """

    mode: BettingMode

    append: bool = False

    # 单式专用
    budget: Optional[int] = None

    # 胆拖/复式结构计数
    # 例如：
    #   前区 2胆 + 5拖 -> front_dan_count=2, front_tuo_count=5
    #   后区 1胆 + 2拖 -> back_dan_count=1, back_tuo_count=2
    front_dan_count: int = 0
    front_tuo_count: int = 0
    back_dan_count: int = 0
    back_tuo_count: int = 0

    def __post_init__(self) -> None:
        mode = str(self.mode).strip().lower()

        if mode not in {"single", "dantuo"}:
            raise ValueError("mode 必须是 'single' 或 'dantuo'")

        object.__setattr__(self, "mode", mode)

        for name in (
            "front_dan_count",
            "front_tuo_count",
            "back_dan_count",
            "back_tuo_count",
        ):
            value = getattr(self, name)

            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} 必须是整数")

            if value < 0:
                raise ValueError(f"{name} 不能小于 0")

        if not isinstance(self.append, bool):
            raise TypeError("append 必须是 bool")

        if mode == "single":
            self._validate_single()
        else:
            self._validate_dantuo()

    @classmethod
    def single(cls, budget: int, append: bool = False) -> "BettingPlan":
        """创建单式方案。预算是单式的输入条件。"""
        return cls(
            mode="single",
            budget=budget,
            append=append,
        )

    @classmethod
    def dantuo(
        cls,
        front_dan_count: int,
        front_tuo_count: int,
        back_dan_count: int,
        back_tuo_count: int,
        append: bool = False,
    ) -> "BettingPlan":
        """
        创建胆拖方案。

        胆拖不允许传入 budget。
        金额由 Calculator 根据组合注数计算。
        """
        return cls(
            mode="dantuo",
            append=append,
            budget=None,
            front_dan_count=front_dan_count,
            front_tuo_count=front_tuo_count,
            back_dan_count=back_dan_count,
            back_tuo_count=back_tuo_count,
        )

    def _validate_single(self) -> None:
        if self.budget is None:
            raise ValueError("单式必须设置 budget")

        if isinstance(self.budget, bool) or not isinstance(self.budget, int):
            raise TypeError("单式 budget 必须是整数")

        if self.budget <= 0:
            raise ValueError("单式 budget 必须大于 0")

        counts = (
            self.front_dan_count,
            self.front_tuo_count,
            self.back_dan_count,
            self.back_tuo_count,
        )

        if any(counts):
            raise ValueError("单式不能设置胆拖结构")

    def _validate_dantuo(self) -> None:
        # 胆拖预算绝不能由用户提前输入。
        if self.budget is not None:
            raise ValueError("胆拖不能提前设置 budget")

        fd = self.front_dan_count
        ft = self.front_tuo_count
        bd = self.back_dan_count
        bt = self.back_tuo_count

        # 至少有一个区存在胆码。
        if fd == 0 and bd == 0:
            raise ValueError("胆拖至少需要前区或后区存在胆码")

        # -----------------------------
        # 前区
        # -----------------------------
        #
        # 前区有胆码：
        #   1~4 个胆
        #   胆+拖 >= 6
        #   总数 <= 35
        #
        # 前区无胆码：
        #   用于后区胆拖
        #   前区至少 5 个号码
        # -----------------------------
        if fd > 0:
            if not 1 <= fd <= 4:
                raise ValueError("前区胆码数量必须为 1~4")

            front_total = fd + ft

            if front_total < 6:
                raise ValueError("前区胆码+拖码数量必须至少为 6")

            if front_total > 35:
                raise ValueError("前区号码总数不能超过 35")
        else:
            if not 5 <= ft <= 35:
                raise ValueError(
                    "后区胆拖时，前区至少需要选择 5 个号码"
                )

        # -----------------------------
        # 后区
        # -----------------------------
        #
        # 后区有胆码：
        #   必须 1 个胆
        #   至少 2 个拖
        #   总数 <= 12
        #
        # 后区无胆码：
        #   前区胆拖模式下必须选择 2 个后区号码。
        # -----------------------------
        if bd > 0:
            if bd != 1:
                raise ValueError("后区胆码数量必须为 1")

            if bt < 2:
                raise ValueError("后区胆码为 1 时，拖码至少需要 2 个")

            if bd + bt > 12:
                raise ValueError("后区号码总数不能超过 12")
        else:
            if bt != 2:
                raise ValueError(
                    "前区胆拖且后区无胆码时，后区必须为 0+2"
                )

    @property
    def dantuo_type(self) -> Optional[str]:
        if self.mode != "dantuo":
            return None

        front = self.front_dan_count > 0
        back = self.back_dan_count > 0

        if front and back:
            return "double_dantuo"

        if front:
            return "front_dantuo"

        return "back_dantuo"

    @property
    def front_structure(self) -> Optional[str]:
        if self.mode != "dantuo":
            return None

        return f"{self.front_dan_count}+{self.front_tuo_count}"

    @property
    def back_structure(self) -> Optional[str]:
        if self.mode != "dantuo":
            return None

        return f"{self.back_dan_count}+{self.back_tuo_count}"
