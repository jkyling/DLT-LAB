"""
DLT-LAB V5.0

Trend Model

号码趋势评分模型
"""


class TrendModel:


    def __init__(self, weight=1.0):

        self.weight = weight



    def score_trend(self, value):

        """
        趋势值评分
        """


        if value >= 0.20:

            return 90


        elif value >= 0.10:

            return 75


        elif value >= 0.05:

            return 60


        else:

            return 40



    def predict(self, trend_feature):


        scores = {}


        for num,data in trend_feature.items():


            trend_score = data.get(
                "trend_score",
                0
            )


            score = self.score_trend(
                trend_score
            )


            scores[num] = round(
                score*self.weight,
                2
            )


        return scores