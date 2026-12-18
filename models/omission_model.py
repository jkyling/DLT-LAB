"""
DLT-LAB V5.0

Omission Model

遗漏评分模型
"""


class OmissionModel:


    def __init__(self, weight=1.0):

        self.weight = weight



    def score_omission(self, omission):

        """
        单个遗漏值评分
        """


        if omission <= 3:

            return 70


        elif omission <= 15:

            return 90


        elif omission <= 30:

            return 65


        else:

            return 40



    def predict(self, omission_feature):


        scores = {}


        for num, data in omission_feature.items():


            omission = data.get(
                "omission",
                100
            )


            score = self.score_omission(
                omission
            )


            scores[num] = round(
                score * self.weight,
                2
            )


        return scores