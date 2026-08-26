"""
DLT-LAB V5.0

Consecutive Feature

大乐透前区连号结构分析
"""


def find_consecutive_groups(numbers):

    numbers = sorted(numbers)

    groups = []

    current = [numbers[0]]


    for i in range(1,len(numbers)):


        if numbers[i] == numbers[i-1]+1:

            current.append(numbers[i])

        else:

            if len(current)>=2:

                groups.append(current)

            current=[numbers[i]]


    if len(current)>=2:

        groups.append(current)


    return groups



def build_consecutive_feature(history):


    features=[]


    for draw in history:


        groups = find_consecutive_groups(
            draw["front"]
        )


        lengths = [
            len(g)
            for g in groups
        ]


        feature={

            # 连号组
            "groups":groups,


            # 每组长度
            "lengths":lengths,


            # 最大连续长度
            "max_length":
                max(lengths)
                if lengths
                else 0,


            # 连号数量
            "count":
                len(groups),


            # 是否二连
            "has_two":
                any(
                    x>=2
                    for x in lengths
                ),


            # 是否三连
            "has_three":
                any(
                    x>=3
                    for x in lengths
                )

        }


        features.append(feature)


    return features