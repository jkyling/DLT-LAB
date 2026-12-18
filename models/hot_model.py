"""
DLT-LAB V5.0

Hot Model

冷热号码评分模型
"""


class HotModel:


    def __init__(self, weight=1.0):

        self.weight = weight



    def predict(self, hot_feature):

        """
        输入:
            hot_feature

        输出:
            {
                number:score
            }
        """


        scores = {}



        for num, data in hot_feature.items():


            hot_score = data.get(
                "hot_score",
                0
            )


            frequency = data.get(
                "frequency",
                0
            )



            # 热度70%
            # 频率30%

            score = (

                hot_score * 70

                +

                min(
                    frequency,
                    20
                )
                /20
                *30

            )


            scores[num] = round(
                score * self.weight,
                2
            )


        return scores