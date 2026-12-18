"""
DLT-LAB V5.2.1
Candidate Generator V2.1

智能候选生成器

升级内容:
------------------------------------------------------------
V2.0:
1. 历史频率概率池
2. CandidateStrategy
3. 概率加权生成
4. 候选预评分
5. 合法性过滤

V2.1:
1. 接入 ScorePredictor 输出
2. 接入 AdaptiveWeight 权重
3. 支持模型融合概率池
4. 支持 hot/frequency/bayesian 等模型评分融合
5. 保留 V2.0 全部接口兼容
6. 为 ModelFusionEngine / RecommendationEngine 提供候选层

大乐透规则:
------------------------------------------------------------
前区:
1-35 选5

后区:
1-12 选2
"""

import random


from recommend.candidate_strategy import CandidateStrategy


class CandidateGeneratorError(Exception):
    pass



class CandidateGenerator:


    VERSION = "2.0.0"


    FRONT_MIN = 1
    FRONT_MAX = 35
    FRONT_COUNT = 5


    BACK_MIN = 1
    BACK_MAX = 12
    BACK_COUNT = 2


    DEFAULT_COUNT = 1000



    # =========================================================
    # 初始化
    # =========================================================


    def __init__(
        self,
        history=None,
        strategy=None,
        model_scores=None,
        model_weights=None,
        seed=None,
        use_history=True,
    ):


        self.history = list(
            history or []
        )


        self.strategy = (
            strategy
            if strategy is not None
            else CandidateStrategy(
                self.history
            )
        )


        self.model_scores = (
            model_scores
            if model_scores is not None
            else {}
        )


        self.model_weights = (
            model_weights
            if model_weights is not None
            else {}
        )


        self.use_history = bool(
            use_history
        )


        self._random = (
            random.Random(seed)
            if seed is not None
            else random.Random()
        )


        self._front_probability = {}
        self._back_probability = {}


        self._history_probability = {}
        self._model_probability = {}


        self._build_probability_pools()



    # =========================================================
    # 更新历史
    # =========================================================


    def set_history(
        self,
        history
    ):


        self.history = list(
            history or []
        )


        self.strategy = CandidateStrategy(
            self.history
        )


        self._build_probability_pools()



    # =========================================================
    # 更新模型评分
    # =========================================================


    def set_model_scores(
        self,
        model_scores,
        model_weights=None,
    ):
        """
        接收 ScorePredictor 输出


        示例:

        {
            "hot":{
                3:90,
                8:85
            },

            "bayesian":{
                3:82,
                8:80
            }
        }


        model_weights:

        {
            "hot":0.2,
            "bayesian":0.5
        }

        """


        self.model_scores = (
            model_scores
            or {}
        )


        if model_weights is not None:

            self.model_weights = (
                model_weights
            )


        self._build_probability_pools()



    # =========================================================
    # 建立概率池
    # =========================================================


    def _build_probability_pools(
        self
    ):


        if self.use_history:


            self._history_probability = (
                self._build_history_probability()
            )

        else:

            self._history_probability = (
                self._uniform_probability(
                    self.FRONT_MAX
                )
            )



        self._model_probability = (
            self.build_model_probability()
        )



        self._front_probability = (
            self._merge_probability(
                self._history_probability,
                self._model_probability,
            )
        )



        self._back_probability = (
            self._build_back_probability()
        )



    # =========================================================
    # 历史概率
    # =========================================================


    def _build_history_probability(
        self
    ):


        frequency = (
            self.strategy.front_frequency()
        )


        return (
            self._frequency_to_probability(
                frequency,
                self.FRONT_MAX,
            )
        )



    # =========================================================
    # 模型融合概率
    # =========================================================


    def build_model_probability(
        self
    ):
        """
        根据 ScorePredictor + AdaptiveWeight
        建立融合号码概率。


        score:

            hot
            omission
            trend
            frequency
            bayesian
            random


        """

        if not self.model_scores:

            return self._uniform_probability(
                self.FRONT_MAX
            )



        scores = {}


        for number in range(
            self.FRONT_MIN,
            self.FRONT_MAX + 1
        ):


            total_score = 0.0


            total_weight = 0.0



            for model_name, values in (
                self.model_scores.items()
            ):


                weight = float(
                    self.model_weights.get(
                        model_name,
                        1.0,
                    )
                )


                if isinstance(
                    values,
                    dict
                ):


                    value = values.get(
                        number,
                        0
                    )


                else:

                    value = 0



                try:

                    value = float(
                        value
                    )

                except:

                    value = 0.0



                total_score += (
                    value
                    *
                    weight
                )


                total_weight += weight



            if total_weight > 0:

                scores[number] = (
                    total_score
                    /
                    total_weight
                )

            else:

                scores[number] = 0



        maximum = max(
            scores.values()
        )


        if maximum <= 0:

            return self._uniform_probability(
                self.FRONT_MAX
            )



        normalized = {

            number:
            score / maximum

            for number,score
            in scores.items()

        }


        total = sum(
            normalized.values()
        )


        return {

            number:
            value / total

            for number,value
            in normalized.items()

        }



    # =========================================================
    # 概率融合
    # =========================================================


    def _merge_probability(
        self,
        history_probability,
        model_probability,
        history_ratio=0.4,
        model_ratio=0.6,
    ):


        result = {}


        for number in range(
            1,
            self.FRONT_MAX + 1
        ):


            result[number] = (
                history_probability.get(
                    number,
                    0
                )
                *
                history_ratio
                +
                model_probability.get(
                    number,
                    0
                )
                *
                model_ratio
            )



        total = sum(
            result.values()
        )


        if total <= 0:

            return self._uniform_probability(
                self.FRONT_MAX
            )



        return {

            number:
            value / total

            for number,value
            in result.items()

        }



    # =========================================================
    # 通用概率
    # =========================================================


    @staticmethod
    def _uniform_probability(
        max_number
    ):


        value = (
            1.0 /
            max_number
        )


        return {

            number:value

            for number
            in range(
                1,
                max_number+1
            )

        }



    @staticmethod
    def _frequency_to_probability(
        frequency,
        max_number,
    ):


        if not frequency:

            return CandidateGenerator._uniform_probability(
                max_number
            )


        data = {

            number:
            float(
                frequency.get(
                    number,
                    0
                )
            )
            +
            1.0

            for number
            in range(
                1,
                max_number+1
            )

        }


        total = sum(
            data.values()
        )


        return {

            number:
            value / total

            for number,value
            in data.items()

        }
        # =========================================================
    # 后区概率
    # =========================================================


    def _build_back_probability(
        self
    ):

        frequency = {}


        for draw in self.history:

            for num in draw.get(
                "back",
                []
            ):

                frequency[num] = (
                    frequency.get(
                        num,
                        0
                    )
                    +
                    1
                )


        return self._frequency_to_probability(
            frequency,
            self.BACK_MAX,
        )



    # =========================================================
    # 对外概率接口
    # =========================================================


    def get_front_probability(
        self
    ):

        return dict(
            self._front_probability
        )


    def get_back_probability(
        self
    ):

        return dict(
            self._back_probability
        )


    def get_model_probability(
        self
    ):

        return dict(
            self._model_probability
        )



    # =========================================================
    # 加权随机抽样
    # =========================================================


    def _weighted_sample(
        self,
        probability,
        count,
    ):

        available = list(
            probability.keys()
        )


        weights = [

            max(
                float(
                    probability[num]
                ),
                0.0
            )

            for num in available

        ]


        selected = []


        for _ in range(count):


            if not available:
                break


            total = sum(
                weights
            )


            if total <= 0:

                index = (
                    self._random.randrange(
                        len(
                            available
                        )
                    )
                )

            else:


                target = (
                    self._random.random()
                    *
                    total
                )


                current = 0.0


                index = (
                    len(
                        available
                    )
                    -
                    1
                )


                for i,w in enumerate(
                    weights
                ):

                    current += w


                    if target <= current:

                        index = i

                        break



            selected.append(
                available.pop(
                    index
                )
            )


            weights.pop(
                index
            )



        return sorted(
            selected
        )



    # =========================================================
    # 前区生成
    # =========================================================


    def generate_front(
        self
    ):


        for _ in range(
            200
        ):


            front = self._weighted_sample(
                self._front_probability,
                self.FRONT_COUNT,
            )


            if self.check_front(
                front
            ):

                return front



        return sorted(

            self._random.sample(

                range(
                    self.FRONT_MIN,
                    self.FRONT_MAX + 1
                ),

                self.FRONT_COUNT

            )

        )



    # =========================================================
    # 后区生成
    # =========================================================


    def generate_back(
        self
    ):


        for _ in range(
            100
        ):


            back = self._weighted_sample(
                self._back_probability,
                self.BACK_COUNT,
            )


            if self.check_back(
                back
            ):

                return back



        return sorted(

            self._random.sample(

                range(
                    self.BACK_MIN,
                    self.BACK_MAX + 1
                ),

                self.BACK_COUNT

            )

        )



    # =========================================================
    # 前区规则
    # =========================================================


    def check_front(
        self,
        front
    ):


        if len(front) != 5:

            return False



        if len(
            set(front)
        ) != 5:

            return False



        if not all(

            self.FRONT_MIN
            <=
            num
            <=
            self.FRONT_MAX

            for num in front

        ):

            return False



        total = sum(
            front
        )


        if total < 50:

            return False


        if total > 120:

            return False



        odd = sum(

            1

            for num in front

            if num % 2

        )


        if odd < 1 or odd > 4:

            return False



        # 连号检测

        consecutive = 0


        nums = sorted(
            front
        )


        for i in range(
            len(nums)-1
        ):

            if (
                nums[i+1]
                -
                nums[i]
                ==
                1
            ):

                consecutive += 1



        if consecutive > 2:

            return False



        # 三区

        low = sum(

            1

            for n in front

            if n <= 12

        )


        high = sum(

            1

            for n in front

            if n >= 25

        )


        if low == 0:

            return False


        if high == 0:

            return False



        return True



    # =========================================================
    # 后区规则
    # =========================================================


    def check_back(
        self,
        back
    ):


        if len(back) != 2:

            return False



        if len(
            set(back)
        ) != 2:

            return False



        return all(

            self.BACK_MIN
            <=
            n
            <=
            self.BACK_MAX

            for n in back

        )



    # =========================================================
    # 候选特征
    # =========================================================


    def extract_features(self, front, back):
        return {
        "front_sum": sum(front),

        "front_odd": sum(
            1
            for number in front
            if number % 2 == 1
        ),

        "front_even": sum(
            1
            for number in front
            if number % 2 == 0
        ),

        "back_sum": sum(back),

        "back_odd": sum(
            1
            for number in back
            if number % 2 == 1
        ),

        "back_even": sum(
            1
            for number in back
            if number % 2 == 0
        ),

        "front_probability": sum(
            self._front_probability.get(
                number,
                0.0,
            )
            for number in front
        ),

        "back_probability": sum(
            self._back_probability.get(
                number,
                0.0,
            )
            for number in back
        ),
    }


    # =========================================================
    # 候选策略评分
    # =========================================================


    def score_candidate(
        self,
        front,
        back,
    ):


        try:

            return float(

                self.strategy.candidate_score(
                    front,
                    back
                )

            )

        except Exception:

            return 0.0



    # =========================================================
    # 生成单个候选
    # =========================================================


    def generate_one(
        self
    ):


        for _ in range(
            500
        ):


            front = self.generate_front()


            back = self.generate_back()



            if not self.check_front(front):

                continue



            if not self.check_back(back):

                continue



            return {


                "front":
                    front,


                "back":
                    back,


                "features":

                    self.extract_features(
                        front,
                        back
                    ),


                "strategy_score":

                    self.score_candidate(
                        front,
                        back
                    )

            }



        raise CandidateGeneratorError(
            "无法生成合法候选"
        )
        # =========================================================
    # 批量生成候选
    # =========================================================


    def generate(
        self,
        count=DEFAULT_COUNT,
        rank=True,
    ):
        """
        批量生成候选方案。


        Parameters
        ----------
        count:
            生成数量

        rank:
            是否按照策略评分排序


        Returns
        -------

        [
            {
                "front":[...],
                "back":[...],
                "strategy_score":xx
            }
        ]

        """


        if count <= 0:

            raise ValueError(
                "count必须大于0"
            )


        candidates = []

        exists = set()


        attempts = 0


        max_attempts = max(
            count * 200,
            2000
        )


        while (
            len(candidates)
            <
            count
            and
            attempts
            <
            max_attempts
        ):


            attempts += 1


            try:

                candidate = (
                    self.generate_one()
                )

            except CandidateGeneratorError:

                continue



            key = (

                tuple(
                    candidate["front"]
                ),

                tuple(
                    candidate["back"]
                )

            )


            if key in exists:

                continue



            exists.add(
                key
            )


            candidates.append(
                candidate
            )



        if len(candidates) < count:

            raise CandidateGeneratorError(

                f"候选生成不足:"
                f"{len(candidates)}/{count}"

            )



        if rank:

            candidates.sort(

                key=lambda item:

                float(
                    item.get(
                        "strategy_score",
                        0.0
                    )
                ),

                reverse=True

            )


        return candidates



    # =========================================================
    # TOP候选
    # =========================================================


    def generate_top(
        self,
        count=1000,
        top_n=100,
    ):
        """
        生成候选后返回TOP N
        """


        if top_n <= 0:

            raise ValueError(
                "top_n必须大于0"
            )


        candidates = self.generate(
            count=count,
            rank=True,
        )


        return candidates[
            :min(
                top_n,
                len(candidates)
            )
        ]



    # =========================================================
    # Pipeline Context接口
    # =========================================================


    def generate_from_context(
        self,
        context,
    ):
        """
        接收 Pipeline Runtime Context。


        V5.2.1:

        context:
        {
            "predictions":{},
            "weights":{},
            "fusion":{},
            "probability":{}
        }

        """


        if not isinstance(
            context,
            dict
        ):

            context = {}



        predictions = context.get(
            "predictions",
            {}
        )


        weights = context.get(
            "weights",
            {}
        )


        if predictions:


            self.set_model_scores(

                predictions,

                weights

            )



        return self.generate(

            count=1000,

            rank=True

        )



    # =========================================================
    # 单候选验证
    # =========================================================


    def validate_candidate(
        self,
        candidate,
    ):
        """
        候选安全验证接口。


        提供给 RecommendationValidator
        前置调用。
        """


        if not isinstance(
            candidate,
            dict
        ):

            return False



        front = candidate.get(
            "front",
            []
        )


        back = candidate.get(
            "back",
            []
        )


        return (

            self.check_front(
                front
            )

            and

            self.check_back(
                back
            )

        )



    # =========================================================
    # 统计信息
    # =========================================================


    def info(
        self
    ):
        """
        模块状态信息
        """


        return {

            "version":

                self.VERSION,


            "name":

                "Candidate Generator",


            "front_range":

                (
                    self.FRONT_MIN,
                    self.FRONT_MAX
                ),


            "front_count":

                self.FRONT_COUNT,


            "back_range":

                (
                    self.BACK_MIN,
                    self.BACK_MAX
                ),


            "back_count":

                self.BACK_COUNT,


            "history_count":

                len(
                    self.history
                ),


            "model_count":

                len(
                    self.model_scores
                ),


            "use_history":

                self.use_history,

        }