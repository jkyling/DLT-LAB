"""
DLT-LAB V5.1

Feature Pipeline

特征流水线
"""


from feature.feature_builder import FeatureBuilder



class FeaturePipeline:


    def __init__(self):

        pass



    def build(
        self,
        history
    ):

        """
        输入历史开奖

        输出全部feature
        """


        builder = FeatureBuilder(
            history
        )


        features = builder.build()


        return features