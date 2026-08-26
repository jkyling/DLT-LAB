"""
DLT-LAB V5.0

Trend Feature

号码趋势变化分析
"""


from collections import Counter



def count_numbers(history):

    counter = Counter()

    for draw in history:

        for num in draw["front"]:

            counter[num] += 1

    return counter



def build_trend_feature(history):


    if not history:

        return {}



    total = len(history)



    recent20 = history[:20]

    recent50 = history[:50]

    recent100 = history[:100]



    c20 = count_numbers(recent20)

    c50 = count_numbers(recent50)

    c100 = count_numbers(recent100)



    features = {}



    for num in range(1,36):


        f20 = c20[num] / len(recent20)

        f50 = c50[num] / len(recent50)

        f100 = c100[num] / len(recent100)



        score = (

            f20 * 0.5 +

            f50 * 0.3 +

            f100 * 0.2

        )


        features[num] = {


            "recent20":
                c20[num],


            "recent50":
                c50[num],


            "recent100":
                c100[num],


            "trend_score":
                round(score,3)

        }


    return features