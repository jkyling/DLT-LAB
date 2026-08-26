import sys
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)
from tools.dlt_calculator_v2 import DLTCalculatorV2



class BetStructureV51:


    def __init__(self):

        self.calc = DLTCalculatorV2()



    def generate_structures(self):

        """
        生成大乐透合法胆拖结构
        """

        structures=[]


        # 前区结构
        front_structures=[

            # 胆+拖

            (1,4),
            (2,3),
            (2,4),
            (3,3),
            (3,4),
            (4,4),
            (4,5)

        ]


        # 后区结构

        back_structures=[


            # 无胆复式

            (0,2),
            (0,3),


            # 有胆

            (1,1),
            (1,2),
            (1,3)

        ]



        for fd,ft in front_structures:


            for bd,bt in back_structures:



                try:


                    result=self.calc.dantuo(

                        [1]*fd,

                        [2]*ft,

                        [3]*bd,

                        [4]*bt

                    )


                    structures.append({

                        "front":

                        f"{fd}+{ft}",


                        "back":

                        f"{bd}+{bt}",


                        "tickets":

                        result["tickets"],


                        "normal":

                        result["normal_money"],


                        "additional":

                        result["additional_money"]

                    })



                except:

                    pass



        return structures



    def filter_budget(

        self,

        budget,

        additional=True

    ):


        data=self.generate_structures()


        result=[]



        for item in data:


            money=(

                item["additional"]

                if additional

                else item["normal"]

            )


            if money <= budget:


                item["money"]=money

                result.append(item)



        return result





if __name__=="__main__":


    model=BetStructureV51()


    print(
        "="*60
    )

    print(
        "DLT-LAB V5.1 官方结构搜索"
    )

    print(
        "="*60
    )



    data=model.filter_budget(

        20,

        True

    )



    for x in data:


        print(x)