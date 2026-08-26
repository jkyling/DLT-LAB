"""
DLT-LAB V5.0
Hot Cold Feature

冷热号码特征模块
"""


from collections import Counter


def build_hotcold_feature(history):

    """
    输入:
        history:
        [
          {
            "front":[1,2,3,4,5],
            "back":[1,2]
          }
        ]

    输出:
        {
          号码:{
              frequency:
              hot_score:
          }
        }
    """


    counter = Counter()


    for draw in history:

        for num in draw["front"]:

            counter[num] += 1


    if not counter:
        return {}


    max_count = max(counter.values())


    features = {}


    for num,count in counter.items():

        features[num] = {

            "frequency": count,

            "hot_score":
                round(
                    count/max_count,
                    3
                )
        }


    return features