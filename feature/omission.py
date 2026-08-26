"""
DLT-LAB V5.0

Omission Feature

号码遗漏特征
"""


def build_omission_feature(history):

    """
    输入:
        history:
        [
          {
            "front":[...],
            "back":[...]
          }
        ]

    返回:
        {
          number:{
              omission:
          }
        }
    """


    omission = {}

    # 初始化1-35
    for num in range(1,36):

        omission[num] = {

            "omission": len(history)

        }


    # 从最新一期开始查找

    for index,draw in enumerate(history):

        for num in draw["front"]:

            if omission[num]["omission"] == len(history):

                omission[num]["omission"] = index



    return omission