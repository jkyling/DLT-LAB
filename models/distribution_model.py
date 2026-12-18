"""
DLT-LAB V5.0

Distribution Model

号码组合分布评分模型
"""


class DistributionModel:


    def __init__(self, weight=1.0):

        self.weight = weight



    def score_odd_even(self, odd, even):


        structure = f"{odd}:{even}"


        good = [

            "2:3",
            "3:2"

        ]


        if structure in good:

            return 90


        return 70



    def predict(self, history):


        scores = []


        previous = None


        for draw in history:


            numbers = draw["front"]


            odd = len(
                [
                    x for x in numbers
                    if x % 2 == 1
                ]
            )


            even = 5 - odd



            score = self.score_odd_even(
                odd,
                even
            )


            scores.append({

                "numbers":
                    numbers,


                "odd_even":
                    f"{odd}:{even}",


                "score":
                    round(
                        score*self.weight,
                        2
                    )

            })


        return scores