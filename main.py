"""
DLT-LAB V5.0

Main Runtime

系统总入口

流程:

数据
 ↓
模型融合
 ↓
概率分析
 ↓
候选号码
 ↓
推荐引擎
 ↓
验证器
 ↓
输出结果

"""

from typing import Any, Dict


from recommend.recommendation_engine import (
    RecommendationEngine,
)

from recommend.recommendation_validator import (
    RecommendationValidator,
)

from score_engine.final_scorer import (
    FinalScorer,
)


class DLTLab:


    VERSION = "5.0.0"


    def __init__(
        self,
        candidate_generator=None,
        model_fusion_engine=None,
        probability_engine=None,
        adaptive_weight=None,
    ):


        self.final_scorer = FinalScorer()


        self.validator = (
            RecommendationValidator()
        )


        self.engine = RecommendationEngine(

            candidate_generator=
                candidate_generator,

            final_scorer=
                self.final_scorer,

            model_fusion_engine=
                model_fusion_engine,

            probability_engine=
                probability_engine,

            adaptive_weight=
                adaptive_weight,

        )


    # ==================================================
    # 主运行接口
    # ==================================================

    def run(

        self,

        budget: float,

        append: bool=False,

        mode: str="all",

        top_n: int=10,

        history=None,

        candidates=None,

    )->Dict[str,Any]:


        result = self.engine.recommend(

            budget=budget,

            append=append,

            mode=mode,

            top_n=top_n,

            history=history,

            candidates=candidates,

        )

        if budget <=0:

           raise ValueError(
             "预算必须大于0"
    )

        print("DEBUG RESULT")
        print(result)


        validation = (
            self.validator.validate(
                result
            )
        )


        result["validation"] = validation


        result["system_version"] = (
            self.VERSION
        )

        result["budget"]=budget

        result["append"]=append

        result["mode"]=mode

        result["top_n"]=top_n
        
        return result




# ==================================================
# CLI运行
# ==================================================

def main():


    print("="*60)

    print(
        "DLT-LAB V5.0"
    )

    print(
        "智能推荐实验系统"
    )

    print("="*60)


    lab = DLTLab()



    result = lab.run(

        budget=30,

        append=True,

        mode="all",

        top_n=10,

    )


    print()


    print(
        "预算:",
        result["budget"]
    )


    print(
        "模式:",
        result["mode"]
    )


    print(
        "推荐数量:",
        result["recommendation_count"]
    )


    print()


    for index,item in enumerate(

        result["recommendations"],

        1

    ):

        print(

            index,

            item

        )


    print()


    print(
        "验证:",
        result["validation"]
    )



if __name__ == "__main__":

    main()