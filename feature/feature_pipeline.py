"""
DLT-LAB V5.0
Feature Pipeline V1.0.0

大乐透特征工程统一入口。

功能：
1. 历史开奖数据标准化
2. Frequency 频率特征
3. Omission 遗漏特征
4. Hot / Cold 热冷特征
5. Latest 最近一期特征
6. 单期开奖特征
7. 候选方案特征
8. 候选号码频率特征
9. 候选号码遗漏特征
10. 和值特征
11. 奇偶特征
12. 连号特征
13. 号码间距特征
14. 区间分布特征
15. 为 Predictor / Fusion / Probability Engine 提供统一输入
"""

from collections import Counter


class FeaturePipelineError(Exception):
    """Feature Pipeline 异常"""
    pass


class FeaturePipeline:

    VERSION = "1.0.0"

    FRONT_MIN = 1
    FRONT_MAX = 35
    FRONT_COUNT = 5

    BACK_MIN = 1
    BACK_MAX = 12
    BACK_COUNT = 2

    def __init__(self, history=None):
        self.history = []

        if history is not None:
            self.set_history(history)

    # ==========================================================
    # 历史数据标准化
    # ==========================================================

    @staticmethod
    def _normalize_numbers(values, minimum, maximum, count):
        if values is None:
            return []

        try:
            values = list(values)
        except Exception:
            return []

        result = []

        for value in values:
            try:
                number = int(value)
            except (TypeError, ValueError):
                continue

            if minimum <= number <= maximum:
                result.append(number)

        result = sorted(set(result))

        if len(result) != count:
            return []

        return result

    @classmethod
    def _normalize_draw(cls, draw):
        if not isinstance(draw, dict):
            return None

        front = cls._normalize_numbers(
            draw.get("front"),
            cls.FRONT_MIN,
            cls.FRONT_MAX,
            cls.FRONT_COUNT,
        )

        back = cls._normalize_numbers(
            draw.get("back"),
            cls.BACK_MIN,
            cls.BACK_MAX,
            cls.BACK_COUNT,
        )

        if not front or not back:
            return None

        return {
            "issue": str(draw.get("issue", "")),
            "front": front,
            "back": back,
        }

    def set_history(self, history):
        """
        设置并标准化历史数据。

        注意：
        测试及旧版接口要求这里直接返回
        标准化后的 history 列表，而不是 self。
        """

        normalized = []

        if history is None:
            history = []

        try:
            iterable = list(history)
        except Exception:
            iterable = []

        for draw in iterable:
            item = self._normalize_draw(draw)

            if item is not None:
                normalized.append(item)

        self.history = normalized

        return normalized

    # ==========================================================
    # 基础统计
    # ==========================================================

    def _front_counter(self):
        counter = Counter()

        for draw in self.history:
            for number in draw["front"]:
                counter[number] += 1

        return {
            number: counter.get(number, 0)
            for number in range(
                self.FRONT_MIN,
                self.FRONT_MAX + 1,
            )
        }

    def _back_counter(self):
        counter = Counter()

        for draw in self.history:
            for number in draw["back"]:
                counter[number] += 1

        return {
            number: counter.get(number, 0)
            for number in range(
                self.BACK_MIN,
                self.BACK_MAX + 1,
            )
        }

    # ==========================================================
    # Frequency
    # ==========================================================

    def build_frequency(self):
        return {
            "front": self._front_counter(),
            "back": self._back_counter(),
        }

    # ==========================================================
    # Omission
    # ==========================================================

    def _calculate_omission(self, key, minimum, maximum):
        """
        计算号码遗漏。

        规则：
        - 最近一期出现：0
        - 倒数第二期出现：1
        - ...
        - 从未出现：历史期数

        例如：
        history = [第1期, 第2期, 第3期, 第4期, 第5期]

        如果号码1只出现在第1期，
        那么当前遗漏 = 4。
        """

        draw_count = len(self.history)

        omission = {}

        for number in range(
            minimum,
            maximum + 1,
        ):
            missing = draw_count

            # 从最近一期开始倒序查找
            for index in range(
                draw_count - 1,
                -1,
                -1,
            ):
                draw = self.history[index]

                if number in draw[key]:
                    missing = (
                        draw_count - 1 - index
                    )
                    break

            omission[number] = missing

        return omission

    def build_omission(self):
        return {
            "front": self._calculate_omission(
                "front",
                self.FRONT_MIN,
                self.FRONT_MAX,
            ),
            "back": self._calculate_omission(
                "back",
                self.BACK_MIN,
                self.BACK_MAX,
            ),
        }

    # ==========================================================
    # Hot / Cold
    # ==========================================================

    def build_hot_cold(self):
        frequency = self.build_frequency()

        def classify(data):
            values = list(data.values())

            if not values:
                return {
                    "hot": [],
                    "warm": [],
                    "cold": [],
                }

            max_value = max(values)
            min_value = min(values)

            if max_value == min_value:
                return {
                    "hot": sorted(data.keys()),
                    "warm": [],
                    "cold": [],
                }

            hot_threshold = (
                min_value
                + (max_value - min_value) * 2 / 3
            )

            cold_threshold = (
                min_value
                + (max_value - min_value) / 3
            )

            hot = []
            warm = []
            cold = []

            for number, value in data.items():
                if value >= hot_threshold:
                    hot.append(number)
                elif value <= cold_threshold:
                    cold.append(number)
                else:
                    warm.append(number)

            return {
                "hot": sorted(hot),
                "warm": sorted(warm),
                "cold": sorted(cold),
            }

        return {
            "front": classify(
                frequency["front"]
            ),
            "back": classify(
                frequency["back"]
            ),
        }

    # ==========================================================
    # Latest
    # ==========================================================

    def build_latest(self):
        if not self.history:
            return {}

        latest = self.history[-1]

        return {
            "issue": latest.get(
                "issue",
                "",
            ),
            "front": list(
                latest.get(
                    "front",
                    [],
                )
            ),
            "back": list(
                latest.get(
                    "back",
                    [],
                )
            ),
        }

    # ==========================================================
    # 单期开奖基础特征
    # ==========================================================

    @staticmethod
    def _consecutive_count(numbers):
        if not numbers:
            return 0

        numbers = sorted(numbers)

        count = 0

        for index in range(
            len(numbers) - 1
        ):
            if (
                numbers[index + 1]
                - numbers[index]
                == 1
            ):
                count += 1

        return count

    @staticmethod
    def _gaps(numbers):
        if not numbers:
            return []

        numbers = sorted(numbers)

        return [
            numbers[index + 1]
            - numbers[index]
            for index in range(
                len(numbers) - 1
            )
        ]

    @staticmethod
    def _distribution(numbers):
        """
        大乐透三区：

        前区：
        1~12
        13~24
        25~35

        后区：
        1~4
        5~8
        9~12
        """

        if not numbers:
            return {
                "low": 0,
                "middle": 0,
                "high": 0,
            }

        low = 0
        middle = 0
        high = 0

        maximum = max(numbers)

        if maximum <= 35:
            for number in numbers:
                if number <= 12:
                    low += 1
                elif number <= 24:
                    middle += 1
                else:
                    high += 1

        return {
            "low": low,
            "middle": middle,
            "high": high,
        }

    @staticmethod
    def _odd_even(numbers):
        odd = sum(
            1
            for number in numbers
            if number % 2 == 1
        )

        even = sum(
            1
            for number in numbers
            if number % 2 == 0
        )

        return {
            "odd": odd,
            "even": even,
        }

    # ==========================================================
    # 单期开奖特征
    # ==========================================================

    def _number_features(self, numbers):
        numbers = sorted(numbers)

        odd_even = self._odd_even(
            numbers
        )

        return {
            "sum": sum(numbers),

            "odd_even": odd_even,

            "consecutive_count":
                self._consecutive_count(
                    numbers
                ),

            "gaps":
                self._gaps(numbers),

            "distribution":
                self._distribution(numbers),
        }

    # ============================================================
    # 单期开奖特征
    # ============================================================

    def extract_draw_features(self, draw):
        """
        提取单期开奖的结构化特征。

        保持 DLT-LAB V5.0 / V5.1 测试兼容结构。

        返回：

        {
            "issue": "26010",

            "front": {
                "sum": {
                    "sum": 36
                },
                "odd": {
                    "count": 2
                },
                "even": {
                    "count": 3
                },
                "consecutive": {
                    "count": 2
                },
                "gaps": {
                    "values": [1, 1, 7, 10],
                    "min": 1,
                    "max": 10
                },
                "numbers": [1, 2, 3, 10, 20]
            },

            "back": {
                "sum": {
                    "sum": 3
                },
                "odd": {
                    "count": 1
                },
                "even": {
                    "count": 1
                },
                "numbers": [1, 2]
            }
        }

        注意：
        _normalize_numbers() 当前为统一版本，
        必须显式传入：
            minimum
            maximum
            count
        """

        if not isinstance(draw, dict):
            raise TypeError(
                "draw 必须是 dict"
            )

        # --------------------------------------------------------
        # 读取号码
        # --------------------------------------------------------

        front = draw.get(
            "front",
            draw.get(
                "front_numbers",
                []
            )
        )

        back = draw.get(
            "back",
            draw.get(
                "back_numbers",
                []
            )
        )

        # --------------------------------------------------------
        # 标准化前区
        # 大乐透前区：1~35，5个
        # --------------------------------------------------------

        front = self._normalize_numbers(
            front,
            self.FRONT_MIN,
            self.FRONT_MAX,
            self.FRONT_COUNT,
        )

        # --------------------------------------------------------
        # 标准化后区
        # 大乐透后区：1~12，2个
        # --------------------------------------------------------

        back = self._normalize_numbers(
            back,
            self.BACK_MIN,
            self.BACK_MAX,
            self.BACK_COUNT,
        )

        # --------------------------------------------------------
        # 排序
        # --------------------------------------------------------

        front = sorted(front)
        back = sorted(back)

        # --------------------------------------------------------
        # 前区和值
        # --------------------------------------------------------

        front_sum = sum(front)

        # --------------------------------------------------------
        # 前区奇偶
        # --------------------------------------------------------

        front_odd = sum(
            1
            for number in front
            if number % 2 == 1
        )

        front_even = sum(
            1
            for number in front
            if number % 2 == 0
        )

        # --------------------------------------------------------
        # 前区连号
        #
        # 例如：
        # [1,2,3,10,20]
        #
        # 1-2 -> 1
        # 2-3 -> 1
        #
        # 所以 consecutive = 2
        # --------------------------------------------------------

        consecutive = 0

        for index in range(
            len(front) - 1
        ):
            if (
                front[index + 1]
                - front[index]
                == 1
            ):
                consecutive += 1

        # --------------------------------------------------------
        # 前区号码间距
        #
        # [1,2,3,10,20]
        #
        # gaps =
        # [1,1,7,10]
        # --------------------------------------------------------

        gaps = []

        for index in range(
            len(front) - 1
        ):
            gaps.append(
                front[index + 1]
                - front[index]
            )

        # --------------------------------------------------------
        # 间距统计
        # --------------------------------------------------------

        if gaps:
            gap_min = min(gaps)
            gap_max = max(gaps)
        else:
            gap_min = 0
            gap_max = 0

        # --------------------------------------------------------
        # 后区和值
        # --------------------------------------------------------

        back_sum = sum(back)

        # --------------------------------------------------------
        # 后区奇偶
        # --------------------------------------------------------

        back_odd = sum(
            1
            for number in back
            if number % 2 == 1
        )

        back_even = sum(
            1
            for number in back
            if number % 2 == 0
        )

        # --------------------------------------------------------
        # 返回统一结构
        # --------------------------------------------------------

        return {
            "issue": draw.get(
                "issue"
            ),

            "front": {
                "sum": {
                    "sum": front_sum
                },

                "odd": {
                    "count": front_odd
                },
                "even": {
                    "count": front_even
                },
                # V1.0 / 测试兼容结构
                "odd_even": {
                    "odd": front_odd,
                    "even": front_even,
                },

                "consecutive": {
                    "count": consecutive
                },
                "consecutive_count": consecutive,
                "gaps": gaps,

                "numbers": front,
            },

            "back": {
                "sum": {
                    "sum": back_sum
                },

            "odd": {
                "count": back_odd
            },

            "even": {
                "count": back_even
            },

            # V1.0 / 测试兼容结构
            "odd_even": {
                "odd": back_odd,
                "even": back_even,
            },

            "numbers": back,
       },
    }
    # ==========================================================
    # 候选方案基础特征
    # ==========================================================

    def _candidate_frequency(
        self,
        numbers,
        frequency,
    ):
        return {
            number: frequency.get(
                number,
                0,
            )
            for number in numbers
        }

    def _candidate_omission(
        self,
        numbers,
        omission,
    ):
        return {
            number: omission.get(
                number,
                len(self.history),
            )
            for number in numbers
        }

    # ==========================================================
    # 候选特征
    # ==========================================================

    def build_candidate_features(
        self,
        candidate,
        features=None,
    ):
        if not isinstance(
            candidate,
            dict,
        ):
            raise FeaturePipelineError(
                "candidate 必须为 dict"
            )

        front = self._normalize_numbers(
            candidate.get("front"),
            self.FRONT_MIN,
            self.FRONT_MAX,
            self.FRONT_COUNT,
        )

        back = self._normalize_numbers(
            candidate.get("back"),
            self.BACK_MIN,
            self.BACK_MAX,
            self.BACK_COUNT,
        )

        if not front or not back:
            raise FeaturePipelineError(
                "candidate 前区或后区数据非法"
            )

        if features is None:
            features = self.build()

        frequency = features.get(
            "frequency",
            {
                "front": {},
                "back": {},
            },
        )

        omission = features.get(
            "omission",
            {
                "front": {},
                "back": {},
            },
        )

        front_feature = self._number_features(
            front
        )

        back_feature = self._number_features(
            back
        )

        return {
            "frequency": {
                "front":
                    self._candidate_frequency(
                        front,
                        frequency.get(
                            "front",
                            {},
                        ),
                    ),
                "back":
                    self._candidate_frequency(
                        back,
                        frequency.get(
                            "back",
                            {},
                        ),
                    ),
            },

            "omission": {
                "front":
                    self._candidate_omission(
                        front,
                        omission.get(
                            "front",
                            {},
                        ),
                    ),
                "back":
                    self._candidate_omission(
                        back,
                        omission.get(
                            "back",
                            {},
                        ),
                    ),
            },

            "sum": {
                "front":
                    front_feature["sum"],
                "back":
                    back_feature["sum"],
            },

            "odd_even": {
                "front":
                    front_feature["odd_even"],
                "back":
                    back_feature["odd_even"],
            },

            "consecutive": {
                "front":
                    front_feature[
                        "consecutive_count"
                    ],
                "back":
                    back_feature[
                        "consecutive_count"
                    ],
            },

            "distribution": {
                "front":
                    front_feature[
                        "distribution"
                    ],
                "back":
                    back_feature[
                        "distribution"
                    ],
            },

            "gaps": {
                "front":
                    front_feature["gaps"],
                "back":
                    back_feature["gaps"],
            },
        }

    # ==========================================================
    # 兼容接口：score_candidate_features
    # ==========================================================

    def score_candidate_features(
        self,
        candidate,
        features=None,
    ):
        """
        V1.0 兼容接口。

        当前阶段不做最终模型评分，
        只负责产生供后续 Score/Fusion Engine
        使用的结构化候选特征。
        """

        return self.build_candidate_features(
            candidate,
            features,
        )

    # ==========================================================
    # 完整 Pipeline
    # ==========================================================

    def build(self,history=None):
        frequency = self.build_frequency()

        omission = self.build_omission()

        hot_cold = self.build_hot_cold()

        latest = self.build_latest()
        if history is not None:
            self.set_history(history)
        return {
            "version": self.VERSION,

            "draw_count": len(
                self.history
            ),

            "frequency": frequency,

            "omission": omission,

            "hot_cold": hot_cold,

            "latest": latest,
        }

    # ==========================================================
    # 信息
    # ==========================================================

    def info(self):
        return {
            "version": self.VERSION,
            "name": "Feature Pipeline",

            "draw_count": len(
                self.history
            ),

            "front_range": (
                self.FRONT_MIN,
                self.FRONT_MAX,
            ),

            "front_count":
                self.FRONT_COUNT,

            "back_range": (
                self.BACK_MIN,
                self.BACK_MAX,
            ),

            "back_count":
                self.BACK_COUNT,
        }
