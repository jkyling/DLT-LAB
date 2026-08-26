"""
DLT-LAB V5.0

Feature Builder

统一生成大乐透特征矩阵
"""


from feature.hotcold import (
    build_hotcold_feature
)

from feature.omission import (
    build_omission_feature
)

from feature.interval import (
    build_interval_feature
)

from feature.sum_feature import (
    build_sum_feature
)

from feature.consecutive import (
    build_consecutive_feature
)

from feature.trend import (
    build_trend_feature
)



class FeatureBuilder:


    def __init__(self, history):

        self.history = history



    def build(self):


        features = {}


        print(
            "正在生成V5特征..."
        )


        features["hotcold"] = (
            build_hotcold_feature(
                self.history
            )
        )


        features["omission"] = (
            build_omission_feature(
                self.history
            )
        )


        features["interval"] = (
            build_interval_feature(
                self.history
            )
        )


        features["sum"] = (
            build_sum_feature(
                self.history
            )
        )


        features["consecutive"] = (
            build_consecutive_feature(
                self.history
            )
        )


        features["trend"] = (
            build_trend_feature(
                self.history
            )
        )


        print(
            "V5特征生成完成"
        )


        return features