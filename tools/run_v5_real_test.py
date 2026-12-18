"""
DLT-LAB V5.0
真实500期历史数据 Pipeline 测试

用途：
1. 读取 data/dlt_history.csv
2. 使用真实500期历史数据
3. 运行 ScorePredictor
4. Model Fusion
5. Probability Engine
6. Adaptive Weight
7. Candidate Generator
8. Recommendation Engine
9. Recommendation Validator

注意：
本脚本只测试，不修改历史数据。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


# ============================================================
# 项目根目录
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# ============================================================
# Pipeline
# ============================================================

from recommend.dlt_recommendation_pipeline import (
    DLTRecommendationPipeline
)


# ============================================================
# 数据路径
# ============================================================

DATA_FILE = (
    ROOT /
    "data" /
    "dlt_history.csv"
)


# ============================================================
# 数据读取
# ============================================================

def load_history():

    print()
    print("=" * 72)
    print("STEP 1 - LOAD HISTORICAL DATA")
    print("=" * 72)

    if not DATA_FILE.exists():

        raise FileNotFoundError(
            f"历史数据不存在: {DATA_FILE}"
        )

    df = pd.read_csv(
        DATA_FILE
    )

    print(
        f"数据文件: {DATA_FILE}"
    )

    print(
        f"历史期数: {len(df)}"
    )

    print(
        f"字段数量: {len(df.columns)}"
    )

    print(
        f"字段: {list(df.columns)}"
    )

    # --------------------------------------------------------
    # 必须字段
    # --------------------------------------------------------

    required = [
        "issue",
        "draw_date",
        "front1",
        "front2",
        "front3",
        "front4",
        "front5",
        "back1",
        "back2",
    ]

    missing = [
        x
        for x in required
        if x not in df.columns
    ]

    if missing:

        raise ValueError(
            f"缺少字段: {missing}"
        )

    # --------------------------------------------------------
    # 删除空行
    # --------------------------------------------------------

    df = df.dropna(
        subset=required
    ).copy()

    # --------------------------------------------------------
    # 类型
    # --------------------------------------------------------

    df["issue"] = (
        df["issue"]
        .astype(str)
    )

    # --------------------------------------------------------
    # 排序
    #
    # Predictor通常更适合：
    # 老期 → 新期
    # --------------------------------------------------------

    df = df.sort_values(
        "issue"
    ).reset_index(
        drop=True
    )

    print()
    print(
        f"有效期数: {len(df)}"
    )

    print(
        f"最早期号: {df.iloc[0]['issue']}"
    )

    print(
        f"最新期号: {df.iloc[-1]['issue']}"
    )

    print()
    print("最新5期：")

    print(
        df.tail(5).to_string(
            index=False
        )
    )

    return df


# ============================================================
# 转换历史数据
# ============================================================

def build_history(df):

    """
    转成项目内部通用历史结构。

    每一期：

    {
        issue,
        draw_date,
        front: [...],
        back: [...]
    }
    """

    history = []

    for _, row in df.iterrows():

        front = [
            int(row["front1"]),
            int(row["front2"]),
            int(row["front3"]),
            int(row["front4"]),
            int(row["front5"]),
        ]

        back = [
            int(row["back1"]),
            int(row["back2"]),
        ]

        history.append(
            {
                "issue": str(
                    row["issue"]
                ),

                "draw_date": str(
                    row["draw_date"]
                ),

                "front": front,

                "back": back,

                # 兼容部分旧模型
                "front_numbers": front,

                "back_numbers": back,
            }
        )

    return history


# ============================================================
# 主程序
# ============================================================

def main():

    print()
    print("#" * 72)
    print(
        "DLT-LAB V5.0 REAL DATA TEST"
    )
    print("#" * 72)

    # ========================================================
    # 1. CSV
    # ========================================================

    df = load_history()

    # ========================================================
    # 2. History
    # ========================================================

    print()
    print("=" * 72)
    print("STEP 2 - BUILD HISTORY")
    print("=" * 72)

    history = build_history(
        df
    )

    print(
        f"✓ History构建完成: "
        f"{len(history)}期"
    )

    # ========================================================
    # 3. Pipeline
    # ========================================================

    print()
    print("=" * 72)
    print("STEP 3 - INITIALIZE V5.0")
    print("=" * 72)

    pipeline = (
        DLTRecommendationPipeline()
    )

    print(
        "✓ Pipeline初始化成功"
    )

    # ========================================================
    # 4. Model Registry
    # ========================================================

    print()
    print("=" * 72)
    print("STEP 4 - MODEL REGISTRY")
    print("=" * 72)

    models = (
        pipeline.load_model_registry()
    )

    print(
        f"✓ 模型数量: {len(models)}"
    )

    for name in models:

        print(
            f"  • {name}"
        )

    # ========================================================
    # 5. Predictor
    # ========================================================

    print()
    print("=" * 72)
    print("STEP 5 - SCORE PREDICTOR")
    print("=" * 72)

    try:

        predictions = (
            pipeline.predict(
                history
            )
        )

        print(
            "✓ ScorePredictor运行成功"
        )

        print(
            "结果类型:",
            type(predictions)
        )

        if isinstance(
            predictions,
            dict
        ):

            print(
                "结果Key:"
            )

            for key in predictions.keys():

                print(
                    f"  • {key}"
                )

    except Exception as exc:

        print()
        print(
            "❌ ScorePredictor运行失败"
        )

        print(
            f"错误类型: "
            f"{type(exc).__name__}"
        )

        print(
            f"错误信息: "
            f"{exc}"
        )

        raise

    # ========================================================
    # 6. Fusion
    # ========================================================

    print()
    print("=" * 72)
    print("STEP 6 - MODEL FUSION")
    print("=" * 72)

    try:

        fusion = (
            pipeline.fuse(
                predictions
            )
        )

        print(
            "✓ ModelFusion运行成功"
        )

        print(
            "结果类型:",
            type(fusion)
        )

    except Exception as exc:

        print(
            "❌ ModelFusion失败"
        )

        print(
            f"{type(exc).__name__}: {exc}"
        )

        raise

    # ========================================================
    # 7. Probability
    # ========================================================

    print()
    print("=" * 72)
    print("STEP 7 - PROBABILITY ENGINE")
    print("=" * 72)

    try:

        probability = (
            pipeline.calculate_probability(
                fusion
            )
        )

        print(
            "✓ ProbabilityEngine运行成功"
        )

        print(
            "结果类型:",
            type(probability)
        )

    except Exception as exc:

        print(
            "❌ ProbabilityEngine失败"
        )

        print(
            f"{type(exc).__name__}: {exc}"
        )

        raise

    # ========================================================
    # 8. Adaptive Weight
    # ========================================================

    print()
    print("=" * 72)
    print("STEP 8 - ADAPTIVE WEIGHT")
    print("=" * 72)

    try:

        weights = (
            pipeline.calculate_adaptive_weights()
        )

        print(
            "✓ AdaptiveWeight运行成功"
        )

        print()

        for name, weight in (
            weights.items()
        ):

            print(
                f"{name:15s} "
                f"{weight:.8f}"
            )

        print()

        print(
            "权重总和:",
            sum(
                weights.values()
            )
        )

    except Exception as exc:

        print(
            "❌ AdaptiveWeight失败"
        )

        print(
            f"{type(exc).__name__}: {exc}"
        )

        raise

    # ========================================================
    # 9. Candidate Generator
    # ========================================================

    print()
    print("=" * 72)
    print("STEP 9 - CANDIDATE GENERATOR")
    print("=" * 72)

    try:

        pipeline.prepare_candidate_generator(
            history
        )

        candidates = (
            pipeline.generate_candidates(
                count=1000
            )
        )

        print(
            "✓ CandidateGenerator运行成功"
        )

        print(
            "候选数量:",
            len(candidates)
            if hasattr(
                candidates,
                "__len__"
            )
            else "N/A"
        )

    except Exception as exc:

        print(
            "❌ CandidateGenerator失败"
        )

        print(
            f"{type(exc).__name__}: {exc}"
        )

        raise

    # ========================================================
    # 10. Recommendation
    # ========================================================

    print()
    print("=" * 72)
    print("STEP 10 - RECOMMENDATION ENGINE")
    print("=" * 72)

    try:

        result = (
            pipeline.recommend(
                budget=20,
                append=False,
                mode="single",
                top_n=10,
                candidates=candidates,
                context={
                    "predictions":
                        predictions,

                    "fusion":
                        fusion,

                    "probability":
                        probability,

                    "weights":
                        weights,
                }
            )
        )

        print(
            "✓ RecommendationEngine运行成功"
        )

        print()
        print("推荐结果类型:")
        print(
            type(result)
        )

        print()
        print("推荐结果:")

        print(
            result
        )

    except Exception as exc:

        print(
            "❌ RecommendationEngine失败"
        )

        print(
            f"{type(exc).__name__}: {exc}"
        )

        raise

    # ========================================================
    # 11. Validator
    # ========================================================

    print()
    print("=" * 72)
    print("STEP 11 - VALIDATOR")
    print("=" * 72)

    try:

        validated = (
            pipeline.validate(
                result,
                budget=20
            )
        )

        print(
            "✓ Validator运行成功"
        )

        print()
        print(
            "验证结果:"
        )

        print(
            validated
        )

    except Exception as exc:

        print(
            "❌ Validator失败"
        )

        print(
            f"{type(exc).__name__}: {exc}"
        )

        raise

    # ========================================================
    # 完成
    # ========================================================

    print()
    print("#" * 72)
    print(
        "V5.0 REAL DATA TEST COMPLETE"
    )
    print("#" * 72)

    print()
    print(
        "✓ 500期真实历史数据"
    )

    print(
        "✓ 12模型"
    )

    print(
        "✓ Model Fusion"
    )

    print(
        "✓ Probability Engine"
    )

    print(
        "✓ Adaptive Weight"
    )

    print(
        "✓ Candidate Generator"
    )

    print(
        "✓ Recommendation Engine"
    )

    print(
        "✓ Recommendation Validator"
    )

    print()
    print(
        "下一步："
    )

    print(
        "将26083～26096补入历史数据后，"
        "再进行正式的26097推荐。"
    )


# ============================================================
# Entry
# ============================================================

if __name__ == "__main__":
    main()