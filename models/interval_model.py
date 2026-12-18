"""
DLT-LAB V5.0

Interval Model

前区区间结构评分模型
"""


class IntervalModel:


    def __init__(self, weight=1.0):

        self.weight = weight



    def score_structure(self, structure):


        high_probability = [

            "2-2-1",

            "2-1-2",

            "1-2-2"

        ]


        middle_probability = [

            "3-1-1",

            "1-3-1",

            "1-1-3"

        ]


        if structure in high_probability:

            return 90


        elif structure in middle_probability:

            return 70


        else:

            return 50



    def predict(self, interval_feature):


        scores=[]


        for item in interval_feature:


            structure = item.get(
                "structure"
            )


            score = self.score_structure(
                structure
            )


            scores.append({

                "structure":
                    structure,


                "score":
                    round(
                        score*self.weight,
                        2
                    )

            })


        return scores