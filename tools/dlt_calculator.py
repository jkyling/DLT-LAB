import math


# =================================
# 大乐透计算器 V1.0
# =================================


class DLTCalculator:


    def __init__(self):

        self.front_max = 35
        self.back_max = 12



    # -------------------------------
    # 组合计算
    # -------------------------------

    def C(self,n,r):

        if r < 0 or r > n:

            return 0

        return math.comb(n,r)



    # -------------------------------
    # 单式计算
    # -------------------------------

    def single(
        self,
        front,
        back
    ):


        if len(front)!=5:

            raise ValueError(
                "前区必须5个号码"
            )


        if len(back)!=2:

            raise ValueError(
                "后区必须2个号码"
            )


        return {

            "type":"单式",

            "tickets":1,

            "money":3,

            "additional":6

        }



    # -------------------------------
    # 胆拖计算
    # -------------------------------

    def dantuo(

        self,

        front_dan,

        front_tuo,

        back_dan,

        back_tuo

    ):


        # 前区检查

        if len(front_dan)>=5:

            raise ValueError(
                "前区胆码错误"
            )


        if len(front_dan)+len(front_tuo)<5:

            raise ValueError(
                "前区号码不足"
            )



        # 后区检查

        if len(back_dan)>=2:

            raise ValueError(
                "后区胆码错误"
            )


        if len(back_dan)+len(back_tuo)<2:

            raise ValueError(
                "后区号码不足"
            )



        # 前区组合

        front_need = 5-len(front_dan)


        front_count=self.C(

            len(front_tuo),

            front_need

        )



        # 后区组合

        back_need = 2-len(back_dan)


        back_count=self.C(

            len(back_tuo),

            back_need

        )



        tickets = (

            front_count *

            back_count

        )



        return {


            "type":"胆拖",


            "front_dan":front_dan,


            "front_tuo":front_tuo,


            "back_dan":back_dan,


            "back_tuo":back_tuo,


            "front_count":front_count,


            "back_count":back_count,


            "tickets":tickets,


            "money":tickets*3,


            "additional":tickets*6

        }



# =================================
# 测试
# =================================


if __name__=="__main__":



    calc=DLTCalculator()



    print("="*50)

    print(
        "DLT官方计算器测试"
    )

    print("="*50)



    # 单式

    print()


    print(
        calc.single(

            [3,8,17,25,32],

            [4,11]

        )
    )



    print()


    # 胆拖测试

    result=calc.dantuo(

        front_dan=[
            3,
            8,
            17
        ],


        front_tuo=[
            22,
            25,
            31
        ],


        back_dan=[
            4
        ],


        back_tuo=[
            8,
            11
        ]

    )


    print(result)