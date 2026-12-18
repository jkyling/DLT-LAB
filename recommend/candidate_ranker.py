"""
DLT-LAB V5.0
Candidate Ranker

候选号码排序器

职责：
1. 接收 Candidate Generator 产生的候选
2. 对候选进行基础合法性检查
3. 计算候选概率分
4. 获取 Candidate Strategy 分数
5. 计算 Rank Score
6. 去除重复候选
7. 按综合分数降序排列
8. 返回 Top N

注意：
CandidateRanker 不负责生成号码。

完整链路：

Feature Pipeline
        ↓
Candidate Strategy
        ↓
Candidate Generator
        ↓
Candidate Ranker
        ↓
Model Fusion Engine
        ↓
Fusion Score Engine
        ↓
Recommendation Fusion
"""

from typing import Any, Dict, Iterable, List, Optional, Tuple


class CandidateRankerError(Exception):
    """Candidate Ranker 基础异常。"""

    pass


class CandidateRanker:

    VERSION = "1.0.0"

    FRONT_MIN = 1
    FRONT_MAX = 35
    FRONT_COUNT = 5

    BACK_MIN = 1
    BACK_MAX = 12
    BACK_COUNT = 2

    DEFAULT_STRATEGY_WEIGHT = 0.70
    DEFAULT_PROBABILITY_WEIGHT = 0.30

    def __init__(
        self,
        strategy=None,
        front_probability: Optional[Dict[int, float]] = None,
        back_probability: Optional[Dict[int, float]] = None,
        strategy_weight: float = DEFAULT_STRATEGY_WEIGHT,
        probability_weight: float = DEFAULT_PROBABILITY_WEIGHT,
    ):
        """
        Parameters
        ----------
        strategy:
            CandidateStrategy 实例，可选。

        front_probability:
            前区号码概率。

        back_probability:
            后区号码概率。

        strategy_weight:
            Strategy Score 权重。

        probability_weight:
            概率 Score 权重。
        """

        self.strategy = strategy

        self.front_probability = dict(
            front_probability or {}
        )

        self.back_probability = dict(
            back_probability or {}
        )

        self.strategy_weight = float(
            strategy_weight
        )

        self.probability_weight = float(
            probability_weight
        )

        self._validate_weights()

    # ==========================================================
    # 初始化检查
    # ==========================================================

    def _validate_weights(self):
        if self.strategy_weight < 0:
            raise ValueError(
                "strategy_weight 不能小于0"
            )

        if self.probability_weight < 0:
            raise ValueError(
                "probability_weight 不能小于0"
            )

        total = (
            self.strategy_weight
            +
            self.probability_weight
        )

        if total <= 0:
            raise ValueError(
                "Ranker权重总和必须大于0"
            )

    # ==========================================================
    # 候选 Key
    # ==========================================================

    @staticmethod
    def candidate_key(candidate) -> Tuple:
        """
        获取候选唯一Key。

        支持：

        {
            "front": [...],
            "back": [...]
        }
        """

        if not isinstance(candidate, dict):
            raise CandidateRankerError(
                "候选必须是dict"
            )

        front = candidate.get(
            "front",
            []
        )

        back = candidate.get(
            "back",
            []
        )

        return (
            tuple(sorted(front)),
            tuple(sorted(back)),
        )

    # ==========================================================
    # 基础合法性
    # ==========================================================

    def validate_candidate(
        self,
        candidate,
    ) -> bool:
        """
        验证候选是否满足大乐透基础结构。
        """

        if not isinstance(candidate, dict):
            return False

        front = candidate.get(
            "front"
        )

        back = candidate.get(
            "back"
        )

        if not isinstance(front, (list, tuple)):
            return False

        if not isinstance(back, (list, tuple)):
            return False

        if len(front) != self.FRONT_COUNT:
            return False

        if len(back) != self.BACK_COUNT:
            return False

        if len(set(front)) != self.FRONT_COUNT:
            return False

        if len(set(back)) != self.BACK_COUNT:
            return False

        try:
            front = [
                int(number)
                for number in front
            ]

            back = [
                int(number)
                for number in back
            ]
        except (
            TypeError,
            ValueError,
        ):
            return False

        if not all(
            self.FRONT_MIN <= number <= self.FRONT_MAX
            for number in front
        ):
            return False

        if not all(
            self.BACK_MIN <= number <= self.BACK_MAX
            for number in back
        ):
            return False

        return True

    # ==========================================================
    # Strategy Score
    # ==========================================================

    def get_strategy_score(
        self,
        candidate,
    ) -> float:
        """
        获取 Candidate Strategy 分数。

        优先级：

        1. candidate["strategy_score"]
        2. strategy.candidate_score()
        3. 0
        """

        if not isinstance(candidate, dict):
            return 0.0

        value = candidate.get(
            "strategy_score"
        )

        if value is not None:
            try:
                return float(value)
            except (
                TypeError,
                ValueError,
            ):
                pass

        if self.strategy is not None:
            front = candidate.get(
                "front",
                []
            )

            back = candidate.get(
                "back",
                []
            )

            method = getattr(
                self.strategy,
                "candidate_score",
                None
            )

            if callable(method):
                try:
                    return float(
                        method(
                            front,
                            back
                        )
                    )
                except Exception:
                    return 0.0

        return 0.0

    # ==========================================================
    # 概率评分
    # ==========================================================

    @staticmethod
    def _normalize_score(
        value: float,
    ) -> float:
        """
        将分数限制在0~1。

        Strategy Score 可能已经是0~1，
        这里统一做保护。
        """

        try:
            value = float(value)
        except (
            TypeError,
            ValueError,
        ):
            return 0.0

        if value < 0:
            return 0.0

        if value > 1:
            return 1.0

        return value

    def _number_probability(
        self,
        number,
        probability,
    ) -> float:

        try:
            return max(
                float(
                    probability.get(
                        number,
                        0.0
                    )
                ),
                0.0
            )
        except (
            TypeError,
            ValueError,
        ):
            return 0.0

    def get_probability_score(
        self,
        candidate,
    ) -> float:
        """
        计算候选概率评分。

        前区：
            平均号码概率

        后区：
            平均号码概率

        最终：
            (front_score + back_score) / 2

        如果没有概率池：
            返回0。
        """

        if not isinstance(candidate, dict):
            return 0.0

        front = candidate.get(
            "front",
            []
        )

        back = candidate.get(
            "back",
            []
        )

        if not front or not back:
            return 0.0

        if not self.front_probability:
            front_score = 0.0
        else:
            front_values = [
                self._number_probability(
                    number,
                    self.front_probability
                )
                for number in front
            ]

            front_score = (
                sum(front_values)
                /
                len(front_values)
            )

        if not self.back_probability:
            back_score = 0.0
        else:
            back_values = [
                self._number_probability(
                    number,
                    self.back_probability
                )
                for number in back
            ]

            back_score = (
                sum(back_values)
                /
                len(back_values)
            )

        return self._normalize_score(
            (
                front_score
                +
                back_score
            )
            /
            2.0
        )

    # ==========================================================
    # Rank Score
    # ==========================================================

    def calculate_rank_score(
        self,
        candidate,
    ) -> float:
        """
        计算 Rank Score。

        Rank Score =
            Strategy Score * strategy_weight
            +
            Probability Score * probability_weight
        """

        strategy_score = self._normalize_score(
            self.get_strategy_score(
                candidate
            )
        )

        probability_score = self._normalize_score(
            self.get_probability_score(
                candidate
            )
        )

        total_weight = (
            self.strategy_weight
            +
            self.probability_weight
        )

        score = (
            strategy_score
            *
            self.strategy_weight
            +
            probability_score
            *
            self.probability_weight
        ) / total_weight

        return round(
            score,
            6
        )

    # ==========================================================
    # 候选包装
    # ==========================================================

    def rank_one(
        self,
        candidate,
    ) -> Dict[str, Any]:
        """
        对单个候选评分。

        不修改原始 candidate，
        返回新的结果对象。
        """

        if not self.validate_candidate(
            candidate
        ):
            raise CandidateRankerError(
                "候选号码结构非法"
            )

        result = dict(candidate)

        strategy_score = (
            self.get_strategy_score(
                candidate
            )
        )

        probability_score = (
            self.get_probability_score(
                candidate
            )
        )

        rank_score = (
            self.calculate_rank_score(
                candidate
            )
        )

        result["strategy_score"] = round(
            self._normalize_score(
                strategy_score
            ),
            6
        )

        result["probability_score"] = round(
            self._normalize_score(
                probability_score
            ),
            6
        )

        result["rank_score"] = rank_score

        result["ranker_version"] = (
            self.VERSION
        )

        return result

    # ==========================================================
    # 批量排序
    # ==========================================================

    def rank(
        self,
        candidates: Optional[
            Iterable[Dict[str, Any]]
        ],
        top_n: Optional[int] = None,
        deduplicate: bool = True,
        skip_invalid: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        批量排序。

        Parameters
        ----------
        candidates:
            候选列表。

        top_n:
            返回前N名。

        deduplicate:
            是否去重。

        skip_invalid:
            是否跳过非法候选。
            False时遇到非法候选直接抛异常。
        """

        if candidates is None:
            return []

        if top_n is not None:
            if int(top_n) <= 0:
                raise ValueError(
                    "top_n必须大于0"
                )

            top_n = int(top_n)

        results = []

        seen = set()

        for candidate in candidates:

            if not self.validate_candidate(
                candidate
            ):
                if skip_invalid:
                    continue

                raise CandidateRankerError(
                    "发现非法候选"
                )

            key = self.candidate_key(
                candidate
            )

            if deduplicate:
                if key in seen:
                    continue

                seen.add(key)

            result = self.rank_one(
                candidate
            )

            results.append(
                result
            )

        # 稳定排序：
        #
        # 第一优先级：
        # rank_score
        #
        # 第二优先级：
        # strategy_score
        #
        # 第三优先级：
        # probability_score
        #
        # 最后使用号码本身，
        # 保证完全相同分数时结果稳定。

        results.sort(
            key=lambda item: (
                float(
                    item.get(
                        "rank_score",
                        0.0
                    )
                ),
                float(
                    item.get(
                        "strategy_score",
                        0.0
                    )
                ),
                float(
                    item.get(
                        "probability_score",
                        0.0
                    )
                ),
                tuple(
                    item.get(
                        "front",
                        []
                    )
                ),
                tuple(
                    item.get(
                        "back",
                        []
                    )
                ),
            ),
            reverse=True
        )

        if top_n is not None:
            return results[
                :top_n
            ]

        return results

    # ==========================================================
    # Top N
    # ==========================================================

    def top_n(
        self,
        candidates,
        n=10,
    ):
        """
        rank() 的快捷接口。
        """

        return self.rank(
            candidates,
            top_n=n,
            deduplicate=True,
            skip_invalid=True,
        )

    # ==========================================================
    # 信息
    # ==========================================================

    def info(self):
        return {
            "version": self.VERSION,
            "name": "Candidate Ranker",
            "strategy_weight": (
                self.strategy_weight
            ),
            "probability_weight": (
                self.probability_weight
            ),
            "front_probability_count": len(
                self.front_probability
            ),
            "back_probability_count": len(
                self.back_probability
            ),
        }