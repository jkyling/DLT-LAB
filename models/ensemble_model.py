"""
DLT-LAB V5.0

Ensemble Model

多模型融合评分
"""


class EnsembleModel:


    def __init__(self):


        self.weights = {

            "hot":0.15,

            "omission":0.15,

            "trend":0.15,

            "frequency":0.10,

            "interval":0.15,

            "sum":0.10,

            "consecutive":0.10,

            "distribution":0.05,

            "random":0.05

        }



    def merge_number_scores(
        self,
        model_results
    ):


        final_score = {}


        for model_name,result in model_results.items():


            weight = self.weights.get(
                model_name,
                0
            )


            for num,score in result.items():


                if num not in final_score:

                    final_score[num]=0



                final_score[num] += (

                    score * weight

                )



        return {

            num:
            round(score,2)

            for num,score
            in final_score.items()

        }