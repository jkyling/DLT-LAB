"""
DLT-LAB V5.0

Frequency Model

长期频率评分模型
"""


class FrequencyModel:


    def __init__(self, weight=1.0):

        self.weight = weight



    def predict(self, hot_feature):


        scores = {}


        frequencies = [

            data.get(
                "frequency",
                0
            )

            for data in hot_feature.values()

        ]


        if not frequencies:

            return scores



        max_frequency = max(
            frequencies
        )


        min_frequency = min(
            frequencies
        )



        diff = max_frequency - min_frequency



        for num,data in hot_feature.items():


            freq = data.get(
                "frequency",
                0
            )



            if diff == 0:

                score = 70


            else:

                score = (

                    50 +

                    (
                        freq-min_frequency
                    )
                    /
                    diff
                    *
                    50

                )



            scores[num] = round(
                score*self.weight,
                2
            )



        return scores