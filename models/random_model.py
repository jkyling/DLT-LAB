"""
DLT-LAB V5.0

Random Model

随机基准模型
"""

import random



class RandomModel:


    def __init__(self, weight=1.0):

        self.weight = weight



    def predict(self, numbers):


        scores = {}


        for num in numbers:


            scores[num] = round(

                random.uniform(
                    50,
                    70
                )
                *
                self.weight,

                2
            )


        return scores