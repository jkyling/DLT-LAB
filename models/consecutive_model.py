"""
DLT-LAB V5.0

Consecutive Model

连号结构评分模型
"""


class ConsecutiveModel:


    def __init__(self, weight=1.0):

        self.weight = weight



    def score_consecutive(self, feature):


        max_length = feature.get(
            "max_length",
            0
        )


        count = feature.get(
            "count",
            0
        )


        # 三连号

        if max_length >= 3:

            return 90



        # 二连号

        elif max_length == 2:


            if count >= 2:

                return 85

            else:

                return 80



        # 无连号

        else:

            return 65



    def predict(self, consecutive_feature):


        scores=[]


        for item in consecutive_feature:


            score = self.score_consecutive(
                item
            )


            scores.append({

                "groups":
                    item.get(
                        "groups",
                        []
                    ),


                "score":
                    round(
                        score*self.weight,
                        2
                    )

            })


        return scores