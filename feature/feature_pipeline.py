"""
DLT-LAB V5.0
Feature Pipeline

统一特征计算入口。

职责：
1. 接收历史开奖数据
2. 标准化数据格式
3. 计算基础统计特征
4. 输出统一 Feature Dictionary
5. 为 Model Registry / FinalScorer 提供统一输入

设计原则：
- 不负责最终评分
- 不负责推荐
- 不修改原始数据
- 不依赖具体模型实现
- 支持未来扩展双色球、福彩3D等项目

大乐透默认规则：
前区：1-35，选5
后区：1-12，选2
"""

from __future__ import annotations

from collections import Counter
from typing import Any, Dict, Iterable, List, Optional, Sequence


class FeaturePipeline:
    """统一特征工程管道。"""

    VERSION = "1.0.0"

    FRONT_MIN = 1
    FRONT_MAX = 35
    FRONT_PICK = 5

    BACK_MIN = 1
    BACK_MAX = 12
    BACK_PICK = 2

    def __init__(
        self,
        history: Optional[Iterable[Any]] = None,
    ):
        self.history: List[Dict[str, Any]] = []

        if history is not None:
            self.set_history(history)

    # =========================================================
    # 数据标准化
    # =========================================================

    @staticmethod
    def _get_value(
        item: Any,
        *names: str,
        default=None,
    ):
        """从 dict / object 中读取字段。"""

        if isinstance(item, dict):
            for name in names:
                if name in item:
                    return item[name]

        else:
            for name in names:
                if hasattr(item, name):
                    return getattr(item, name)

        return default

    @staticmethod
    def _to_int(value: Any) -> Optional[int]:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _normalize_draw(
        self,
        item: Any,
    ) -> Optional[Dict[str, Any]]:
        """
        将一条开奖记录统一为：

        {
            "issue": "...",
            "front": [1,2,3,4,5],
            "back": [1,2]
        }
        """

        if isinstance(item, dict):
            front = self._get_value(
                item,
                "front",
                "front_numbers",
            )

            back = self._get_value(
                item,
                "back",
                "back_numbers",
            )

            if front is None:
                front = [
                    item.get(f"front{i}")
                    for i in range(1, 6)
                ]

            if back is None:
                back = [
                    item.get(f"back{i}")
                    for i in range(1, 3)
                ]

        else:
            front = self._get_value(
                item,
                "front",
                "front_numbers",
            )

            back = self._get_value(
                item,
                "back",
                "back_numbers",
            )

            if front is None:
                front = [
                    self._get_value(
                        item,
                        f"front{i}",
                    )
                    for i in range(1, 6)
                ]

            if back is None:
                back = [
                    self._get_value(
                        item,
                        f"back{i}",
                    )
                    for i in range(1, 3)
                ]

        if front is None or back is None:
            return None

        front_values = [
            self._to_int(x)
            for x in front
        ]

        back_values = [
            self._to_int(x)
            for x in back
        ]

        if any(x is None for x in front_values):
            return None

        if any(x is None for x in back_values):
            return None

        front_values = sorted(front_values)
        back_values = sorted(back_values)

        if len(front_values) != self.FRONT_PICK:
            return None

        if len(back_values) != self.BACK_PICK:
            return None

        if len(set(front_values)) != self.FRONT_PICK:
            return None

        if len(set(back_values)) != self.BACK_PICK:
            return None

        if not all(
            self.FRONT_MIN <= x <= self.FRONT_MAX
            for x in front_values
        ):
            return None

        if not all(
            self.BACK_MIN <= x <= self.BACK_MAX
            for x in back_values
        ):
            return None

        issue = self._get_value(
            item,
            "issue",
            "draw_no",
            "lotteryDrawNum",
            default="",
        )

        draw_date = self._get_value(
            item,
            "draw_date",
            "date",
            default="",
        )

        return {
            "issue": str(issue),
            "draw_date": str(draw_date),
            "front": front_values,
            "back": back_values,
        }

    def set_history(
        self,
        history: Iterable[Any],
    ) -> List[Dict[str, Any]]:
        """设置并标准化历史数据。"""

        normalized = []

        for item in history:
            draw = self._normalize_draw(item)

            if draw is not None:
                normalized.append(draw)

        self.history = normalized

        return self.history

    # =========================================================
    # 基础统计
    # =========================================================

    def _front_counter(self) -> Counter:
        counter = Counter()

        for draw in self.history:
            counter.update(draw["front"])

        return counter

    def _back_counter(self) -> Counter:
        counter = Counter()

        for draw in self.history:
            counter.update(draw["back"])

        return counter

    def _frequency(
        self,
        counter: Counter,
        number_range: Sequence[int],
    ) -> Dict[int, int]:
        return {
            number: counter.get(number, 0)
            for number in number_range
        }

    # =========================================================
    # 热冷特征
    # =========================================================

    def _hot_cold(
        self,
        counter: Counter,
        number_range: Sequence[int],
        window: int = 20,
    ) -> Dict[int, str]:
        """根据最近窗口期出现次数划分 hot / warm / cold。"""

        recent = self.history[-window:]

        recent_counter = Counter()

        for draw in recent:
            if counter is self._front_counter():
                recent_counter.update(draw["front"])
            else:
                recent_counter.update(draw["back"])

        values = [
            recent_counter.get(number, 0)
            for number in number_range
        ]

        if not values:
            return {}

        ordered = sorted(values)

        low = ordered[len(ordered) // 3]
        high = ordered[(len(ordered) * 2) // 3]

        result = {}

        for number in number_range:
            value = recent_counter.get(number, 0)

            if value <= low:
                result[number] = "cold"
            elif value >= high:
                result[number] = "hot"
            else:
                result[number] = "warm"

        return result

    # =========================================================
    # 遗漏特征
    # =========================================================

    def _omission(
        self,
        number_range: Sequence[int],
        area: str = "front",
    ) -> Dict[int, int]:

        result = {}

        for number in number_range:

            omission = len(self.history)

            for index, draw in enumerate(
                reversed(self.history)
            ):
                if number in draw[area]:
                    omission = index
                    break

            result[number] = omission

        return result

    # =========================================================
    # 奇偶特征
    # =========================================================

    @staticmethod
    def _odd_even(
        numbers: Sequence[int],
    ) -> Dict[str, int]:

        odd = sum(
            1 for x in numbers
            if x % 2 == 1
        )

        even = len(numbers) - odd

        return {
            "odd": odd,
            "even": even,
        }

    # =========================================================
    # 和值
    # =========================================================

    @staticmethod
    def _sum_feature(
        numbers: Sequence[int],
    ) -> Dict[str, Any]:

        total = sum(numbers)

        return {
            "sum": total,
            "average": (
                total / len(numbers)
                if numbers
                else 0
            ),
        }

    # =========================================================
    # 连号
    # =========================================================

    @staticmethod
    def _consecutive_count(
        numbers: Sequence[int],
    ) -> int:

        values = sorted(numbers)

        count = 0

        for i in range(1, len(values)):
            if values[i] == values[i - 1] + 1:
                count += 1

        return count

    # =========================================================
    # 区间分布
    # =========================================================

    @staticmethod
    def _distribution(
        numbers: Sequence[int],
        section_count: int = 5,
        max_number: int = 35,
    ) -> List[int]:

        if section_count <= 0:
            return []

        width = max_number / section_count

        result = [0] * section_count

        for number in numbers:
            index = int((number - 1) / width)

            if index >= section_count:
                index = section_count - 1

            result[index] += 1

        return result

    # =========================================================
    # 间距
    # =========================================================

    @staticmethod
    def _gaps(
        numbers: Sequence[int],
    ) -> List[int]:

        values = sorted(numbers)

        if len(values) <= 1:
            return []

        return [
            values[i] - values[i - 1]
            for i in range(1, len(values))
        ]

    # =========================================================
    # 单期特征
    # =========================================================

    def extract_draw_features(
        self,
        draw: Dict[str, Any],
    ) -> Dict[str, Any]:

        front = draw["front"]
        back = draw["back"]

        return {
            "issue": draw.get("issue", ""),

            "front": {
                "sum": self._sum_feature(front),
                "odd_even": self._odd_even(front),
                "consecutive_count":
                    self._consecutive_count(front),
                "distribution":
                    self._distribution(front),
                "gaps":
                    self._gaps(front),
            },

            "back": {
                "sum": self._sum_feature(back),
                "odd_even": self._odd_even(back),
                "consecutive_count":
                    self._consecutive_count(back),
                "gaps":
                    self._gaps(back),
            },
        }

    # =========================================================
    # 全量 Feature
    # =========================================================

    def build(
        self,
        history: Optional[Iterable[Any]] = None,
    ) -> Dict[str, Any]:

        if history is not None:
            self.set_history(history)

        front_range = range(
            self.FRONT_MIN,
            self.FRONT_MAX + 1,
        )

        back_range = range(
            self.BACK_MIN,
            self.BACK_MAX + 1,
        )

        front_counter = self._front_counter()
        back_counter = self._back_counter()

        return {
            "version": self.VERSION,

            "draw_count": len(self.history),

            "frequency": {
                "front": self._frequency(
                    front_counter,
                    front_range,
                ),
                "back": self._frequency(
                    back_counter,
                    back_range,
                ),
            },

            "omission": {
                "front": self._omission(
                    front_range,
                    "front",
                ),
                "back": self._omission(
                    back_range,
                    "back",
                ),
            },

            "hot_cold": {
                "front": self._hot_cold(
                    front_counter,
                    front_range,
                ),
                "back": self._hot_cold(
                    back_counter,
                    back_range,
                ),
            },

            "latest": (
                self.extract_draw_features(
                    self.history[-1]
                )
                if self.history
                else {}
            ),
        }

    # =========================================================
    # 候选号码特征
    # =========================================================

    def score_candidate_features(
        self,
        candidate: Dict[str, Any],
        features: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:

        if features is None:
            features = self.build()

        front = sorted(
            int(x)
            for x in candidate.get("front", [])
        )

        back = sorted(
            int(x)
            for x in candidate.get("back", [])
        )

        front_frequency = features[
            "frequency"
        ]["front"]

        back_frequency = features[
            "frequency"
        ]["back"]

        front_omission = features[
            "omission"
        ]["front"]

        back_omission = features[
            "omission"
        ]["back"]

        return {
            "frequency": {
                "front": sum(
                    front_frequency.get(x, 0)
                    for x in front
                ),
                "back": sum(
                    back_frequency.get(x, 0)
                    for x in back
                ),
            },

            "omission": {
                "front": sum(
                    front_omission.get(x, 0)
                    for x in front
                ),
                "back": sum(
                    back_omission.get(x, 0)
                    for x in back
                ),
            },

            "sum": {
                "front": sum(front),
                "back": sum(back),
            },

            "odd_even": {
                "front":
                    self._odd_even(front),
                "back":
                    self._odd_even(back),
            },

            "consecutive": {
                "front":
                    self._consecutive_count(front),
                "back":
                    self._consecutive_count(back),
            },

            "distribution": {
                "front":
                    self._distribution(front),
            },

            "gaps": {
                "front":
                    self._gaps(front),
                "back":
                    self._gaps(back),
            },
        }

    # =========================================================
    # 信息接口
    # =========================================================

    def info(self) -> Dict[str, Any]:

        return {
            "version": self.VERSION,
            "draw_count": len(self.history),
            "front_range": (
                self.FRONT_MIN,
                self.FRONT_MAX,
            ),
            "front_pick": self.FRONT_PICK,
            "back_range": (
                self.BACK_MIN,
                self.BACK_MAX,
            ),
            "back_pick": self.BACK_PICK,
        }