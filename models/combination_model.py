"""
DLT-LAB V5.1

Combination Model

组合概率 / 组合优化模型

职责：
1. 接收候选组合
2. 接收号码基础评分
3. 计算组合级评分
4. 输出组合评分结果

输入：
    combination
    number_score

输出：
    {
        "score": float,
        "combination": ...,
        "number_score": ...,
        "metadata": ...
    }
"""


class CombinationModel:

    VERSION = "1.0.0"

    def __init__(
        self,
        weight_number=0.7,
        weight_structure=0.3,
    ):
        """
        参数
        ----
        weight_number:
            基础号码评分权重

        weight_structure:
            组合结构评分权重
        """

        self.weight_number = float(
            weight_number
        )

        self.weight_structure = float(
            weight_structure
        )

        total = (
            self.weight_number
            +
            self.weight_structure
        )

        if total <= 0:
            raise ValueError(
                "CombinationModel权重总和必须大于0"
            )

        # 自动归一化
        self.weight_number /= total
        self.weight_structure /= total

    # ==========================================================
    # 主接口
    # ==========================================================

    def predict(
        self,
        combination,
        number_score,
    ):
        """
        对一个候选组合进行评分。
        """

        if combination is None:
            raise ValueError(
                "combination不能为空"
            )

        try:
            number_score = float(
                number_score
            )
        except (
            TypeError,
            ValueError,
        ) as exc:

            raise ValueError(
                "number_score必须是数字"
            ) from exc

        structure_score = (
            self.structure_score(
                combination
            )
        )

        final_score = (
            number_score
            *
            self.weight_number
            +
            structure_score
            *
            self.weight_structure
        )

        return {
            "score": float(
                final_score
            ),

            "combination":
                combination,

            "number_score":
                float(number_score),

            "structure_score":
                float(structure_score),

            "metadata": {

                "version":
                    self.VERSION,

                "weight_number":
                    self.weight_number,

                "weight_structure":
                    self.weight_structure,
            },
        }

    # ==========================================================
    # 组合结构评分
    # ==========================================================

    def structure_score(
        self,
        combination,
    ):
        """
        组合结构评分。

        当前阶段使用基础结构指标：

        1. 前区数量是否合法
        2. 后区数量是否合法
        3. 前区和值
        4. 奇偶结构
        5. 连号结构
        6. 前后区范围

        注意：
        这里不是最终预测概率，
        而是组合结构质量评分。
        """

        if not isinstance(
            combination,
            dict,
        ):
            return 0.0

        front = combination.get(
            "front",
            []
        )

        back = combination.get(
            "back",
            []
        )

        if not front or not back:
            return 0.0

        score = 0.0

        # --------------------------------------------------
        # 前区合法性
        # --------------------------------------------------

        if (
            len(front) == 5
            and len(set(front)) == 5
            and all(
                1 <= n <= 35
                for n in front
            )
        ):
            score += 20.0

        # --------------------------------------------------
        # 后区合法性
        # --------------------------------------------------

        if (
            len(back) == 2
            and len(set(back)) == 2
            and all(
                1 <= n <= 12
                for n in back
            )
        ):
            score += 10.0

        # --------------------------------------------------
        # 前区和值
        # --------------------------------------------------

        front_sum = sum(front)

        if 70 <= front_sum <= 110:

            score += 20.0

        elif 60 <= front_sum <= 120:

            score += 10.0

        # --------------------------------------------------
        # 奇偶结构
        # --------------------------------------------------

        odd = sum(
            1
            for n in front
            if n % 2 == 1
        )

        if odd in (2, 3):

            score += 20.0

        elif odd in (1, 4):

            score += 10.0

        # --------------------------------------------------
        # 连号
        # --------------------------------------------------

        sorted_front = sorted(
            front
        )

        consecutive = 0

        for i in range(
            len(sorted_front) - 1
        ):

            if (
                sorted_front[i + 1]
                -
                sorted_front[i]
                == 1
            ):

                consecutive += 1

        if consecutive == 1:

            score += 15.0

        elif consecutive == 2:

            score += 10.0

        elif consecutive == 0:

            score += 5.0

        # --------------------------------------------------
        # 前区三区覆盖
        # --------------------------------------------------

        low = sum(
            1
            for n in front
            if 1 <= n <= 12
        )

        middle = sum(
            1
            for n in front
            if 13 <= n <= 24
        )

        high = sum(
            1
            for n in front
            if 25 <= n <= 35
        )

        if low > 0 and high > 0:

            score += 15.0

        elif middle > 0:

            score += 5.0

        return min(
            float(score),
            100.0
        )

    # ==========================================================
    # 信息
    # ==========================================================

    def info(self):

        return {

            "name":
                "Combination Model",

            "version":
                self.VERSION,

            "weight_number":
                self.weight_number,

            "weight_structure":
                self.weight_structure,
        }