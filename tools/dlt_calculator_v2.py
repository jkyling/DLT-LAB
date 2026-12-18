import math


class DLTCalculatorV2:


    # ==========================
    # 组合计算
    # ==========================

    def C(self,n,r):

        if r < 0 or r > n:

            return 0

        return math.comb(n,r)



    # ==========================
    # 单式
    # ==========================

    def single(self):

        return {

            "tickets":1,

            "normal_money":3,

            "additional_money":6

        }



    # ==========================
    # 胆拖计算
    # ==========================

    def dantuo(

        self,

        front_dan,

        front_tuo,

        back_dan,

        back_tuo

    ):


        fd=len(front_dan)

        ft=len(front_tuo)


        bd=len(back_dan)

        bt=len(back_tuo)



        # ----------------------
        # 合法检查
        # ----------------------


        if fd+ft < 5:

            raise Exception(
                "前区号码不足5个"
            )


        if bd+bt < 2:

            raise Exception(
                "后区号码不足2个"
            )


        if fd > 4:

            raise Exception(
                "前区胆码最多4个"
            )


        if bd > 1:

            raise Exception(
                "后区胆码最多1个"
            )



        # ----------------------
        # 前区组合
        # ----------------------

        front_choose = 5-fd


        front_count=self.C(
            ft,
            front_choose
        )



        # ----------------------
        # 后区组合
        # ----------------------

        back_choose=2-bd


        back_count=self.C(
            bt,
            back_choose
        )



        tickets = (
            front_count *
            back_count
        )



        return {


            "front_structure":

            f"{fd}+{ft}",



            "back_structure":

            f"{bd}+{bt}",



            "tickets":

            tickets,


            "normal_money":

            tickets*3,


            "additional_money":

            tickets*6


        }




# ==========================
# 测试
# ==========================


if __name__=="__main__":


    calc=DLTCalculatorV2()



    print(
        "大乐透官方胆拖计算器 V2.0"
    )


    print("="*40)



    # 测试:
    # 前区3+3
    # 后区1+2


    r=calc.dantuo(

        front_dan=[
            3,8,17
        ],


        front_tuo=[
            22,25,31
        ],


        back_dan=[
            4
        ],


        back_tuo=[
            8,11
        ]

    )


    print(r)



    print()



    # 前区4+5
    # 后区0+1


    r2=calc.dantuo(

        front_dan=[
            3,8,17,22
        ],


        front_tuo=[
            25,27,29,31,33
        ],


        back_dan=[],


        back_tuo=[
            11
        ]

    )


    print(r2)