"""
DLT-LAB V5.0

Sum Model

前区和值评分模型
"""


class SumModel:


    def __init__(self, weight=1.0):

        self.weight = weight



    def score_sum(self, value):


        if 70 <= value <= 120:

            return 90


        elif 50 <= value <70:

            return 70


        elif 120 < value <=140:

            return 70


        else:

            return 50



    def predict(self, sum_feature):


        scores=[]


        for item in sum_feature:


            value = item.get(
                "sum",
                0
            )


            score = self.score_sum(
                value
            )


            scores.append({

                "sum":
                    value,


                "score":
                    round(
                        score*self.weight,
                        2
                    )

            })


        return scores