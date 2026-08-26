"""
DLT-LAB V5.0

Run Recommend V2.1

Candidate Generator Integrated

"""

import time


from recommend.recommendation_engine import (
    RecommendationEngine,
)


from recommend.candidate_generator import (
    CandidateGenerator,
)



class RunRecommendError(Exception):
    pass



class RecommendRunner:


    VERSION = "2.1.0"



    def __init__(
        self,
        engine=None,
        generator=None,
    ):


        self.engine = (

            engine

            if engine is not None

            else RecommendationEngine()

        )


        self.generator = (

            generator

            if generator is not None

            else CandidateGenerator()

        )



    # =====================================
    # 生成候选
    # =====================================


    def generate_candidates(
        self,
        count=10000,
    ):


        start=time.time()


        candidates = (

            self.generator.generate(
                count
            )

        )


        elapsed = (

            time.time()
            -
            start

        )


        return {


            "candidates":
                candidates,


            "count":
                len(candidates),


            "elapsed":
                round(
                    elapsed,
                    4
                )

        }



    # =====================================
    # 推荐入口
    # =====================================


    def run(
        self,
        budget,
        append,
        mode,
        top_n=10,
        candidate_count=10000,
    ):



        if budget <= 0:

            raise ValueError(
                "预算必须大于0"
            )


        if top_n <= 0:

            raise ValueError(
                "top_n必须大于0"
            )



        pool = (

            self.generate_candidates(
                candidate_count
            )

        )



        result = (

            self.engine.recommend(

                budget=budget,

                append=append,

                mode=mode,

                top_n=top_n,

                candidates=
                    pool["candidates"],

            )

        )



        result["candidate_info"]={

            "generated":

                pool["count"],


            "elapsed":

                pool["elapsed"],

        }



        return result




    # =====================================
    # 输出
    # =====================================


    def format_output(
        self,
        result,
    ):


        lines=[]


        lines.append(
            "="*60
        )


        lines.append(
            "DLT-LAB V5.0 大乐透智能推荐"
        )


        lines.append(
            "="*60
        )


        lines.append(
            f"预算:{result['budget']}元"
        )


        lines.append(
            f"模式:{result['mode']}"
        )


        lines.append(
            f"追加:{result['append']}"
        )


        if "candidate_info" in result:


            lines.append(

                "候选池:"
                +
                str(
                    result[
                        "candidate_info"
                    ][
                        "generated"
                    ]
                )

                +

                "组"

            )



        lines.append("")


        for index,item in enumerate(

            result[
                "recommendations"
            ],

            start=1

        ):


            lines.append(

                f"NO.{index}"

            )


            lines.append(

                "前区:"
                +
                str(
                    item["front"]
                )

            )


            lines.append(

                "后区:"
                +
                str(
                    item["back"]
                )

            )


            lines.append(

                "评分:"
                +
                str(
                    item.get(
                        "score",
                        0
                    )
                )

            )


            lines.append("")



        lines.append(
            "="*60
        )


        return "\n".join(
            lines
        )





def main():


    print(
        "DLT-LAB V5.0"
    )


    budget=float(

        input(
            "预算:"
        )

    )


    append=(

        input(
            "追加(y/n):"
        )
        .lower()
        ==
        "y"

    )


    mode=input(
        "模式:"
    )


    runner=RecommendRunner()


    result=runner.run(

        budget,

        append,

        mode,

        10,

        10000,

    )


    print(

        runner.format_output(
            result
        )

    )



if __name__=="__main__":

    main()