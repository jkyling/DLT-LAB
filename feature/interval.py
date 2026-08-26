"""
DLT-LAB V5.0

Interval Feature

前区号码区间分布特征
"""


def build_interval_feature(history):

    """
    输入:
        history

    返回:
        每期区间结构统计
    """


    features = []


    for draw in history:

        low = 0
        middle = 0
        high = 0


        for num in draw["front"]:

            if 1 <= num <= 12:

                low += 1


            elif 13 <= num <= 24:

                middle += 1


            elif 25 <= num <= 35:

                high += 1



        features.append({

            "low": low,

            "middle": middle,

            "high": high,

            "structure":
                f"{low}-{middle}-{high}"

        })


    return features