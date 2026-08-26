"""
DLT-LAB V5.0

Sum Feature

大乐透前区和值特征
"""


def build_sum_feature(history):

    """
    计算每期开奖和值

    返回:
    [
        {
            "sum":90,
            "avg":102.5,
            "deviation":-12.5
        }
    ]
    """


    features = []


    sums = []


    # 先计算所有和值

    for draw in history:

        total = sum(draw["front"])

        sums.append(total)



    if not sums:

        return []



    avg_sum = sum(sums) / len(sums)



    for value in sums:


        features.append({

            "sum": value,


            "avg":
                round(
                    avg_sum,
                    2
                ),


            "deviation":
                round(
                    value - avg_sum,
                    2
                )

        })


    return features