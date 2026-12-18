"""
DLT-LAB V5.0

Candidate Strategy

候选号码策略层

Version:
    1.0.0
"""


import math



class CandidateStrategy:


    VERSION = "1.0.0"



    def __init__(
        self,
        history=None,
    ):


        self.history = history or []



    # =====================================
    # 号码概率计算
    # =====================================


    def calculate_number_probability(
        self,
        numbers,
        max_number,
    ):


        result={}



        total=sum(
            numbers.values()
        )


        if total == 0:


            weight=1/max_number


            for i in range(
                1,
                max_number+1
            ):

                result[i]=weight


            return result



        for i in range(
            1,
            max_number+1
        ):


            result[i]=(

                numbers.get(
                    i,
                    0
                )

                /

                total

            )


        return result





    # =====================================
    # 前区频率分析
    # =====================================


    def front_frequency(
        self,
    ):


        freq={}


        for i in range(
            1,
            36
        ):

            freq[i]=0



        for draw in self.history:


            front=draw.get(
                "front",
                []
            )


            for n in front:


                freq[n]+=1



        return freq





    # =====================================
    # 后区频率分析
    # =====================================


    def back_frequency(
        self,
    ):


        freq={}


        for i in range(
            1,
            13
        ):

            freq[i]=0



        for draw in self.history:


            back=draw.get(
                "back",
                []
            )


            for n in back:


                freq[n]+=1



        return freq





    # =====================================
    # 热冷评分
    # =====================================


    def hot_cold_score(
        self,
        number,
        frequency,
        max_frequency,
    ):


        if max_frequency==0:

            return 0.5



        return (

            frequency.get(
                number,
                0
            )

            /

            max_frequency

        )





    # =====================================
    # 奇偶评分
    # =====================================


    def odd_even_score(
        self,
        numbers,
    ):


        odd=sum(

            1

            for x in numbers

            if x % 2

        )


        if odd in (
            2,
            3
        ):

            return 1.0



        return 0.5





    # =====================================
    # 和值评分
    # =====================================


    def sum_score(
        self,
        numbers,
    ):


        total=sum(
            numbers
        )


        if 70 <= total <= 110:

            return 1.0



        if 50 <= total <=120:

            return 0.7



        return 0.3





    # =====================================
    # 三区评分
    # =====================================


    def zone_score(
        self,
        numbers,
    ):


        low=sum(

            1

            for n in numbers

            if n<=12

        )


        mid=sum(

            1

            for n in numbers

            if 13<=n<=24

        )


        high=sum(

            1

            for n in numbers

            if n>=25

        )



        count=[
            low,
            mid,
            high
        ]



        if min(count)==0:

            return 0.4



        return 1.0





    # =====================================
    # 候选综合评分
    # =====================================


    def candidate_score(
        self,
        front,
        back,
    ):



        score=0



        score += (

            self.sum_score(
                front
            )
            *
            0.35

        )



        score += (

            self.odd_even_score(
                front
            )
            *
            0.25

        )



        score += (

            self.zone_score(
                front
            )
            *
            0.25

        )



        score += (

            self.sum_score(
                back
            )
            *
            0.15

        )



        return round(
            score,
            4
        )





    # =====================================
    # 策略过滤
    # =====================================


    def validate_candidate(
        self,
        front,
        back,
    ):


        if len(front)!=5:

            return False



        if len(back)!=2:

            return False



        if len(set(front))!=5:

            return False



        if len(set(back))!=2:

            return False



        if sum(front)<50:

            return False



        if sum(front)>120:

            return False



        return True





    def info(self):


        return {

            "version":
                self.VERSION,

            "name":
                "Candidate Strategy"

        }