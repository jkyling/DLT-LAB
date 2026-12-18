"""
DLT-LAB V5.0
Unified Recommendation Entry
"""

from recommend.dlt_recommendation_pipeline import (
    DLTRecommendationPipeline
)


class RecommendRunner:

    VERSION="2.0.0"
    RUNNER_VERSION="5.1.0"

    def __init__(
        self,
        pipeline=None,
        generator=None
    ):

        self.pipeline = (   
            pipeline
            if pipeline is not None
            else DLTRecommendationPipeline()
        )
        self.generator = generator

    def run(
        self,
        budget=20,
        append=False,
        mode="single",
        top_n=10,
        candidates=None,
        candidate_count=10000,
    ):

        if candidates is not None:

           return self.pipeline.run(
            budget=budget,
            append=append,
            mode=mode,
            top_n=top_n,
            candidates=candidates,
        )

        return self.pipeline.run(
        budget=budget,
        append=append,
        mode=mode,
        top_n=top_n,
        candidate_count=candidate_count,
    )
    
    @staticmethod
    def format_output(result):

        lines = []

        lines.append("=" * 70)
        lines.append(
            "DLT-LAB V5.1 智能推荐系统"
        )
        lines.append("=" * 70)

        lines.append(
            f"Pipeline: "
            f"{result.get('pipeline_version')}"
        )

        lines.append(
            f"预算: "
            f"{result.get('budget')} 元"
        )

        lines.append(
            f"模式: "
            f"{result.get('mode')}"
        )

        lines.append(
            f"追加: "
            f"{result.get('append')}"
        )

        lines.append(
            f"候选池: "
            f"{result.get('candidate_count')} 组"
        )

        lines.append("")
        lines.append(
            "TOP 10"
        )
        lines.append("-" * 70)

        recommendations = (
            result.get(
                "recommendations",
                []
            )
        )

        # RecommendationEngine
        # 通常返回 dict
        if isinstance(
            recommendations,
            dict
        ):

            recommendations = (
                recommendations.get(
                    "recommendations",
                    []
                )
            )

        for index, item in enumerate(
            recommendations,
            start=1
        ):

            if isinstance(
                item,
                dict
            ):

                front = item.get(
                    "front",
                    ""
                )

                back = item.get(
                    "back",
                    ""
                )

                score = item.get(
                    "score",
                    0
                )

                lines.append(
                    f"{index:02d}. "
                    f"前区: {front} "
                    f"| 后区: {back} "
                    f"| Score: {score}"
                )

            else:

                lines.append(
                    f"{index:02d}. {item}"
                )

        lines.append("-" * 70)

        # Pipeline状态
        lines.append(
            "Pipeline状态:"
        )

        modules = {
            "Feature": result.get(
                "features"
            ),
            "Models": result.get(
                "models"
            ),
            "Prediction": result.get(
                "predictions"
            ),
            "Probability": result.get(
                "probabilities"
            ),
            "Fusion": result.get(
                "fusion"
            ),
            "AdaptiveWeight": result.get(
                "weights"
            ),
            "Learning": result.get(
                "learning"
            ),
            "Performance": result.get(
                "performance"
            ),
        }

        for name, value in modules.items():

            status = (
                "OK"
                if value is not None
                else "SKIP"
            )

            lines.append(
                f"  [{status}] {name}"
            )

        lines.append("=" * 70)

        return "\n".join(
            lines
        )


def main():

    print("=" * 70)
    print(
        "DLT-LAB V5.1"
    )
    print(
        "Probability + Fusion + Adaptive Weight + Learning"
    )
    print("=" * 70)

    try:

        budget = float(
            input(
                "预算:"
            )
        )

        append = (
            input(
                "追加(y/n):"
            )
            .strip()
            .lower()
            == "y"
        )

        mode = input(
            "模式(单式/胆拖):"
        ).strip()

        if not mode:
            mode = "单式"

        runner = RecommendRunner()

        result = runner.run(
            budget=budget,
            append=append,
            mode=mode,
            top_n=10,
            candidate_count=10000,
        )

        print()

        print(
            runner.format_output(
                result
            )
        )

    except KeyboardInterrupt:

        print(
            "\n用户取消。"
        )

    except Exception as exc:

        print()
        print(
            "❌ 推荐失败:"
        )
        print(exc)

        raise


if __name__ == "__main__":
    main()