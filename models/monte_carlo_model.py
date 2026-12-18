"""
DLT-LAB V5.1

Monte Carlo Model

蒙特卡洛组合模拟模型
"""


import random



class MonteCarloModel:


    def __init__(
        self,
        simulations=10000
    ):

        self.simulations = simulations



    def generate_front(self):

        """
        随机生成前区5个号码
        """

        return sorted(

            random.sample(

                range(1,36),

                5

            )

        )



    def generate_back(self):

        """
        随机生成后区2个号码
        """

        return sorted(

            random.sample(

                range(1,13),

                2

            )

        )



    def score_combination(
        self,
        front
    ):


        score = 50



        # 和值

        total = sum(front)



        if 70 <= total <=120:

            score +=20



        # 奇偶

        odd=len(

            [
                x for x in front
                if x%2==1

            ]

        )


        if odd in [2,3]:

            score+=15



        # 连号

        for i in range(4):

            if front[i+1]-front[i]==1:

                score+=5

                break



        return score



    def simulate(self):


        results={}



        for _ in range(
            self.simulations
        ):


            front=self.generate_front()


            back=self.generate_back()



            score=self.score_combination(

                front

            )



            key=(

                tuple(front),

                tuple(back)

            )



            results[key]=score



        return sorted(

            results.items(),

            key=lambda x:x[1],

            reverse=True

        )