"""
DLT-LAB V5.0
Scheme Generator

职责：
------------------------------------------------------------
根据 NumberScorer 输出的号码评分生成投注方案。

支持：

1. 单式 5+2
2. 胆拖
3. 胆码 + 拖码
4. 评分驱动组合
5. 组合去重
6. 组合排序
7. 前区/后区独立评分

注意：
------------------------------------------------------------
本模块不负责预算。

预算由：
    BudgetOptimizer

负责。

本模块只回答：

“哪些号码组合值得作为候选方案？”
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Any, Dict, Iterable, List, Optional


@dataclass
class NumberItem:
    number: int
    score: float


@dataclass
class BetCombination:
    """
    单个完整号码组合。
    """

    front: List[int]
    back: List[int]

    score: float = 0.0

    front_score: float = 0.0
    back_score: float = 0.0

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )

    def to_dict(self):
        return {
            "front": list(
                self.front
            ),
            "back": list(
                self.back
            ),
            "score": self.score,
            "front_score":
                self.front_score,
            "back_score":
                self.back_score,
            "metadata":
                dict(
                    self.metadata
                ),
        }


@dataclass
class DantuoCombination:
    """
    胆拖方案。
    """

    front_dan: List[int]
    front_tuo: List[int]

    back_dan: List[int]
    back_tuo: List[int]

    combination_count: int

    score: float = 0.0

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )

    def to_dict(self):
        return {
            "front_dan":
                list(
                    self.front_dan
                ),
            "front_tuo":
                list(
                    self.front_tuo
                ),
            "back_dan":
                list(
                    self.back_dan
                ),
            "back_tuo":
                list(
                    self.back_tuo
                ),
            "combination_count":
                self.combination_count,
            "score":
                self.score,
            "metadata":
                dict(
                    self.metadata
                ),
        }


class SchemeGenerator:

    FRONT_MIN = 1
    FRONT_MAX = 35

    BACK_MIN = 1
    BACK_MAX = 12

    FRONT_PICK = 5
    BACK_PICK = 2

    # ============================================================
    # 初始化
    # ============================================================

    def __init__(
        self,
        front_scores=None,
        back_scores=None,
    ):

        self.front_scores = (
            self._normalize_scores(
                front_scores
            )
        )

        self.back_scores = (
            self._normalize_scores(
                back_scores
            )
        )

    # ============================================================
    # 设置评分
    # ============================================================

    def set_scores(
        self,
        front_scores=None,
        back_scores=None,
    ):

        if front_scores is not None:

            self.front_scores = (
                self._normalize_scores(
                    front_scores
                )
            )

        if back_scores is not None:

            self.back_scores = (
                self._normalize_scores(
                    back_scores
                )

            )

    # ============================================================
    # 单式组合
    # ============================================================

    def generate_single(
        self,
        count: int = 10,
        candidate_front_count: int = 10,
        candidate_back_count: int = 6,
    ) -> List[BetCombination]:
        """
        根据号码评分生成TOP组合。

        注意：
        不从所有C(35,5)*C(12,2)
        组合进行暴力枚举。

        默认先建立高评分候选池，
        再进行组合。
        """

        count = max(
            0,
            int(count),
        )

        if count == 0:
            return []

        front_candidates = (
            self._get_top_numbers(
                self.front_scores,
                candidate_front_count,
            )
        )

        back_candidates = (
            self._get_top_numbers(
                self.back_scores,
                candidate_back_count,
            )
        )

        if len(front_candidates) < 5:
            raise ValueError(
                "前区候选号码不足5个"
            )

        if len(back_candidates) < 2:
            raise ValueError(
                "后区候选号码不足2个"
            )

        results = []

        for front in combinations(
            front_candidates,
            5,
        ):

            front_numbers = [
                item.number
                for item in front
            ]

            front_score = (
                self._average_score(
                    front
                )
            )

            for back in combinations(
                back_candidates,
                2,
            ):

                back_numbers = [
                    item.number
                    for item in back
                ]

                back_score = (
                    self._average_score(
                        back
                    )
                )

                score = (
                    front_score
                    *
                    0.7
                    +
                    back_score
                    *
                    0.3
                )

                results.append(
                    BetCombination(
                        front=sorted(
                            front_numbers
                        ),
                        back=sorted(
                            back_numbers
                        ),
                        score=round(
                            score,
                            6,
                        ),
                        front_score=round(
                            front_score,
                            6,
                        ),
                        back_score=round(
                            back_score,
                            6,
                        ),
                    )
                )

        results.sort(
            key=lambda item:
            item.score,
            reverse=True,
        )

        return self._deduplicate_combinations(
            results
        )[:count]

    # ============================================================
    # 胆拖
    # ============================================================

    def generate_dantuo(
        self,
        front_dan_count: int = 1,
        front_tuo_count: int = 4,
        back_dan_count: int = 0,
        back_tuo_count: int = 2,
        count: int = 10,
    ) -> List[DantuoCombination]:
        """
        根据号码评分生成胆拖。

        例如：

        1 + 4
        0 + 2

        即：

        前区1胆4拖
        后区0胆2拖
        """

        self._validate_dantuo(
            front_dan_count,
            front_tuo_count,
            back_dan_count,
            back_tuo_count,
        )

        count = max(
            0,
            int(count),
        )

        if count == 0:
            return []

        front_ranked = (
            self._get_top_numbers(
                self.front_scores,
                front_dan_count
                +
                front_tuo_count,
            )
        )

        back_ranked = (
            self._get_top_numbers(
                self.back_scores,
                back_dan_count
                +
                back_tuo_count,
            )
        )

        if len(front_ranked) < (
            front_dan_count
            +
            front_tuo_count
        ):

            raise ValueError(
                "前区候选号码不足"
            )

        if len(back_ranked) < (
            back_dan_count
            +
            back_tuo_count
        ):

            raise ValueError(
                "后区候选号码不足"
            )

        # --------------------------------------------------------
        # 选择高分胆码
        # --------------------------------------------------------

        front_dan_items = (
            front_ranked[
                :front_dan_count
            ]
        )

        front_tuo_items = (
            front_ranked[
                front_dan_count:
            ]
        )

        back_dan_items = (
            back_ranked[
                :back_dan_count
            ]
        )

        back_tuo_items = (
            back_ranked[
                back_dan_count:
            ]
        )

        front_dan = [
            item.number
            for item in front_dan_items
        ]

        front_tuo = [
            item.number
            for item in front_tuo_items
        ]

        back_dan = [
            item.number
            for item in back_dan_items
        ]

        back_tuo = [
            item.number
            for item in back_tuo_items
        ]

        # --------------------------------------------------------
        # 组合数
        # --------------------------------------------------------

        front_need = (
            self.FRONT_PICK
            -
            front_dan_count
        )

        back_need = (
            self.BACK_PICK
            -
            back_dan_count
        )

        from math import comb

        combination_count = (
            comb(
                front_tuo_count,
                front_need,
            )
            *
            comb(
                back_tuo_count,
                back_need,
            )
        )

        # --------------------------------------------------------
        # 评分
        # --------------------------------------------------------

        all_front = (
            front_dan_items
            +
            front_tuo_items
        )

        all_back = (
            back_dan_items
            +
            back_tuo_items
        )

        front_score = (
            self._average_score(
                all_front
            )
        )

        back_score = (
            self._average_score(
                all_back
            )
        )

        score = (
            front_score
            *
            0.7
            +
            back_score
            *
            0.3
        )

        result = DantuoCombination(
            front_dan=sorted(
                front_dan
            ),
            front_tuo=sorted(
                front_tuo
            ),
            back_dan=sorted(
                back_dan
            ),
            back_tuo=sorted(
                back_tuo
            ),
            combination_count=combination_count,
            score=round(
                score,
                6,
            ),
            metadata={
                "front_dan_count":
                    front_dan_count,
                "front_tuo_count":
                    front_tuo_count,
                "back_dan_count":
                    back_dan_count,
                "back_tuo_count":
                    back_tuo_count,
                "front_score":
                    front_score,
                "back_score":
                    back_score,
            },
        )

        return [result]

    # ============================================================
    # 混合
    # ============================================================

    def generate_mixed(
        self,
        single_count: int,
        dantuo_config: Dict[str, int],
        single_scheme_count: int = 10,
        dantuo_scheme_count: int = 1,
    ) -> Dict[str, Any]:

        single_results = (
            self.generate_single(
                count=single_scheme_count
            )
        )

        dantuo_results = (
            self.generate_dantuo(
                front_dan_count=
                    dantuo_config.get(
                        "front_dan_count",
                        1,
                    ),
                front_tuo_count=
                    dantuo_config.get(
                        "front_tuo_count",
                        4,
                    ),
                back_dan_count=
                    dantuo_config.get(
                        "back_dan_count",
                        0,
                    ),
                back_tuo_count=
                    dantuo_config.get(
                        "back_tuo_count",
                        2,
                    ),
                count=dantuo_scheme_count,
            )
        )

        return {
            "single_count":
                single_count,

            "single":
                [
                    item.to_dict()
                    for item in single_results
                ],

            "dantuo":
                [
                    item.to_dict()
                    for item in dantuo_results
                ],
        }

    # ============================================================
    # 验证胆拖
    # ============================================================

    def _validate_dantuo(
        self,
        front_dan_count,
        front_tuo_count,
        back_dan_count,
        back_tuo_count,
    ):

        if not (
            1
            <=
            front_dan_count
            <=
            4
        ):

            raise ValueError(
                "前区胆码数量必须为1~4"
            )

        if (
            front_dan_count
            +
            front_tuo_count
            <
            5
        ):

            raise ValueError(
                "前区胆码+拖码至少5个"
            )

        if not (
            0
            <=
            back_dan_count
            <=
            1
        ):

            raise ValueError(
                "后区胆码数量必须为0或1"
            )

        if (
            back_dan_count
            +
            back_tuo_count
            <
            2
        ):

            raise ValueError(
                "后区胆码+拖码至少2个"
            )

        if (
            front_dan_count
            +
            front_tuo_count
            >
            self.FRONT_MAX
        ):

            raise ValueError(
                "前区号码超过35"
            )

        if (
            back_dan_count
            +
            back_tuo_count
            >
            self.BACK_MAX
        ):

            raise ValueError(
                "后区号码超过12"
            )

    # ============================================================
    # 评分排序
    # ============================================================

    def _get_top_numbers(
        self,
        scores: Dict[int, float],
        count: int,
    ) -> List[NumberItem]:

        items = [
            NumberItem(
                number=int(number),
                score=float(score),
            )
            for number, score
            in scores.items()
        ]

        items.sort(
            key=lambda item:
            item.score,
            reverse=True,
        )

        return items[:count]

    # ============================================================
    # 评分平均
    # ============================================================

    @staticmethod
    def _average_score(
        items: Iterable[
            NumberItem
        ],
    ) -> float:

        items = list(
            items
        )

        if not items:
            return 0.0

        return (
            sum(
                item.score
                for item in items
            )
            /
            len(items)
        )

    # ============================================================
    # 去重
    # ============================================================

    @staticmethod
    def _deduplicate_combinations(
        combinations_list:
            List[BetCombination],
    ) -> List[BetCombination]:

        result = []

        seen = set()

        for item in combinations_list:

            key = (
                tuple(item.front),
                tuple(item.back),
            )

            if key in seen:
                continue

            seen.add(
                key
            )

            result.append(
                item
            )

        return result

    # ============================================================
    # 评分输入标准化
    # ============================================================

    @staticmethod
    def _normalize_scores(
        scores,
    ) -> Dict[int, float]:

        if scores is None:
            return {}

        result = {}

        if isinstance(
            scores,
            dict,
        ):

            for number, value in (
                scores.items()
            ):

                try:

                    result[int(number)] = (
                        float(value)
                    )

                except (
                    TypeError,
                    ValueError,
                ):
                    continue

            return result

        if isinstance(
            scores,
            (list, tuple),
        ):

            for index, value in enumerate(
                scores,
                start=1,
            ):

                if isinstance(
                    value,
                    dict,
                ):

                    number = value.get(
                        "number",
                        index,
                    )

                    score = value.get(
                        "score",
                        value.get(
                            "value",
                            0,
                        ),
                    )

                    try:

                        result[
                            int(number)
                        ] = float(
                            score
                        )

                    except (
                        TypeError,
                        ValueError,
                    ):
                        continue

                else:

                    try:

                        result[index] = (
                            float(value)
                        )

                    except (
                        TypeError,
                        ValueError,
                    ):
                        continue

        return result