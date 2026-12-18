"""
DLT-LAB V5.0

Final Scorer

最终综合评分引擎


职责:

1. 接收候选号码
2. 调用多个评分模型
3. 权重融合
4. 输出综合评分


支持:

- 热冷模型
- 遗漏模型
- 频率模型
- 区间模型
- 和值模型
- 奇偶模型
- 连号模型
- Bayesian
- Monte Carlo
- Adaptive Weight


"""


from typing import Dict, Any



class FinalScorer:



    VERSION = "1.0.0"



    def __init__(

        self,

        models=None,

        weights=None,

        adaptive_weight=None,

    ):


        self.models = (

            models

            if models is not None

            else {}

        )


        self.weights = (

            weights

            if weights is not None

            else {}

        )


        self.adaptive_weight = (
            adaptive_weight
        )



    # =================================================
    # 注册模型
    # =================================================


    def register_model(

        self,

        name,

        model,

        weight=1.0,

    ):


        self.models[name]=model


        self.weights[name]=weight



    # =================================================
    # 单模型评分
    # =================================================


    def _model_score(

        self,

        name,

        model,

        candidate,

    ):


        if hasattr(

            model,

            "score"

        ):


            return float(

                model.score(

                    candidate

                )

            )


        if hasattr(

            model,

            "calculate"

        ):


            return float(

                model.calculate(

                    candidate

                )

            )


        if callable(model):


            return float(

                model(candidate)

            )


        return 0.0



    # =================================================
    # 权重获取
    # =================================================


    def _get_weight(

        self,

        name,

    ):


        if self.adaptive_weight:


            if hasattr(

                self.adaptive_weight,

                "get_weight"

            ):


                return (

                    self.adaptive_weight
                    .get_weight(name)

                )



        return self.weights.get(

            name,

            1.0

        )



    # =================================================
    # 主评分接口
    # =================================================


    def score(

        self,

        candidate,

    ) -> Dict[str,Any]:



        model_scores={}


        total_score=0.0


        total_weight=0.0



        for name,model in self.models.items():


            value = self._model_score(

                name,

                model,

                candidate

            )


            weight = self._get_weight(

                name

            )


            model_scores[name]=value



            total_score += (

                value * weight

            )


            total_weight += weight



        if total_weight > 0:


            final_score = (

                total_score /

                total_weight

            )


        else:


            final_score = 0.0




        return {


            "score":

            round(

                final_score,

                4

            ),



            "model_scores":

            model_scores,



            "version":

            self.VERSION

        }




    # =================================================
    # 简化接口
    # =================================================


    def calculate(

        self,

        candidate,

    ):


        return self.score(

            candidate

        )