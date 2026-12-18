# -*- coding: utf-8 -*-

"""
DLT-LAB V5.0
========================================
滚动历史回测 + LearningEngine 学习系统

功能：

1. 自动读取 data/dlt_history.csv
2. 自动按照开奖时间排序
3. 使用 expanding window 滚动预测
4. 每一期只使用该期之前的数据
5. 调用 V5.0 ScorePredictor
6. 调用 LearningEngine.evaluate()
7. 保存模型历史表现到 learning.db
8. PerformanceAnalyzer 分析模型
9. AdaptiveWeight 自动重新计算权重
10. 输出下一期使用的动态权重

重要：

绝不允许未来数据泄漏。

例如：

预测 26050
只能使用：
26049 及以前

不能使用：
26051、26052……
"""

import os
import sys
import argparse
import traceback
from datetime import datetime

import pandas as pd


# ============================================================
# 项目根目录
# ============================================================

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# ============================================================
# V5 Pipeline
# ============================================================

from recommend.dlt_recommendation_pipeline import (
    DLTRecommendationPipeline
)


# ============================================================
# 配置
# ============================================================

DATA_PATH = os.path.join(
    PROJECT_ROOT,
    "data",
    "dlt_history.csv"
)

MODEL_NAMES = [
    "hot",
    "omission",
    "trend",
    "interval",
    "sum",
    "consecutive",
    "frequency",
    "distribution",
    "random",
    "bayesian",
    "monte_carlo",
    "combination",
]


# ============================================================
# 读取历史数据
# ============================================================

def load_history():

    if not os.path.exists(DATA_PATH):

        raise FileNotFoundError(
            f"找不到历史数据文件:\n{DATA_PATH}"
        )

    df = pd.read_csv(
        DATA_PATH,
        dtype={
            "issue": str
        }
    )

    required_columns = [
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
        x for x in required_columns
        if x not in df.columns
    ]

    if missing:

        raise ValueError(
            f"历史数据缺少字段: {missing}"
        )

    # 日期
    df["draw_date"] = pd.to_datetime(
        df["draw_date"],
        errors="coerce"
    )

    # 删除非法记录
    df = df.dropna(
        subset=[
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
    )

    # 数字化
    number_columns = [
        "front1",
        "front2",
        "front3",
        "front4",
        "front5",
        "back1",
        "back2",
    ]

    for col in number_columns:

        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        )

    df = df.dropna(
        subset=number_columns
    )

    # 转整数
    for col in number_columns:

        df[col] = df[col].astype(int)

    # 按日期 + 期号升序
    df = df.sort_values(
        ["draw_date", "issue"]
    ).reset_index(drop=True)

    return df


# ============================================================
# DataFrame → V5 History
# ============================================================

def build_history(df):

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
                "issue": str(row["issue"]),

                "draw_date": (
                    row["draw_date"]
                    .strftime("%Y-%m-%d")
                ),

                "front": front,

                "back": back,

                # 同时保留原始字段
                # 方便 LearningEngine / 其他模块使用
                "front1": front[0],
                "front2": front[1],
                "front3": front[2],
                "front4": front[3],
                "front5": front[4],

                "back1": back[0],
                "back2": back[1],
            }
        )

    return history


# ============================================================
# 实际开奖号码
# ============================================================

def build_actual_numbers(row):

    """
    LearningEngine 当前模型评价使用前区号码。

    V5.0 当前 12 个模型的核心预测空间为：
        前区 01-35

    因此这里返回前区5个实际开奖号码。

    后区号码暂时不直接混入 LearningEngine 的
    前区模型评价，避免把后区号码误判为前区命中。
    """

    front = [
        int(row["front1"]),
        int(row["front2"]),
        int(row["front3"]),
        int(row["front4"]),
        int(row["front5"]),
    ]

    return front

# ============================================================
# 检查数据合法性
# ============================================================

def validate_row(row):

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

    if len(set(front)) != 5:

        return False

    if len(set(back)) != 2:

        return False

    if not all(
        1 <= x <= 35
        for x in front
    ):

        return False

    if not all(
        1 <= x <= 12
        for x in back
    ):

        return False

    return True


# ============================================================
# 获取已经学习的期号
# ============================================================

def get_existing_issues(pipeline):

    existing = set()

    try:

        records = pipeline.repository.get_recent_records(
            limit=100000
        )

        for record in records:

            issue = record.get("issue")

            if issue is not None:

                existing.add(
                    str(issue)
                )

    except Exception as e:

        print(
            f"[WARN] 无法读取已有学习记录: {e}"
        )

    return existing


# ============================================================
# 打印模型结果
# ============================================================

def print_model_prediction_summary(
    predictions,
    pipeline=None,
):
    """Display model status without overstating scoring participation."""

    print()
    print("\u6a21\u578b\u9884\u6d4b\u7ed3\u679c:")

    if not isinstance(predictions, dict):
        print(f"  Type: {type(predictions)}")
        return

    effective_names = set()

    if pipeline is not None:
        try:
            effective_names = {
                str(name).strip().lower()
                for name in pipeline._get_number_weight_model_names(
                    predictions
                )
            }
        except Exception as exc:
            print(
                "  [WARN] "
                "\u65e0\u6cd5\u786e\u8ba4\u6709\u6548\u53f7\u7801\u8bc4\u5206"
                f": {exc}"
            )

    for model_name in MODEL_NAMES:
        normalized_name = str(model_name).strip().lower()

        if model_name not in predictions:
            print(
                f"  {model_name:<16} "
                "[\u7f3a\u5931]"
            )
            continue

        result = predictions[model_name]

        if isinstance(result, dict) and result.get("error"):
            print(
                f"  {model_name:<16} "
                "[\u9884\u6d4b\u9519\u8bef]"
            )
            continue

        status = ""
        if isinstance(result, dict):
            status = str(result.get("status", "")).strip().lower()

        if status == "candidate_stage":
            print(
                f"  {model_name:<16} "
                "[\u5019\u9009\u9636\u6bb5\uff1a"
                "\u672a\u63d0\u4f9b\u771f\u5b9e\u53f7\u7801\u8bc4\u5206]"
            )
        elif normalized_name in effective_names:
            print(
                f"  {model_name:<16} "
                "[\u6709\u6548\u53f7\u7801\u8bc4\u5206]"
            )
        else:
            print(
                f"  {model_name:<16} "
                "[\u8fd4\u56de\u7ed3\u679c\uff0c"
                "\u672a\u786e\u8ba4\u6709\u6548\u53f7\u7801\u8bc4\u5206]"
            )



# ============================================================

def _calculate_backtest_adaptive_weights(
    pipeline,
    predictions,
):
    """??????????????????????"""

    model_names = pipeline._get_number_weight_model_names(
        predictions
    )

    if not model_names:
        return {}

    return pipeline.calculate_adaptive_weights(
        model_names=model_names
    )


def learn_one_period(
    pipeline,
    train_history,
    target_row
):

    issue = str(
        target_row["issue"]
    )

    draw_date = (
        target_row["draw_date"]
        .strftime("%Y-%m-%d")
    )

    actual_numbers = build_actual_numbers(
        target_row
    )

    # ----------------------------------------
    # 预测
    # ----------------------------------------

    features = pipeline._build_features(train_history)
    predictions = pipeline._run_predictor(features, history=train_history)

    if not predictions:

        raise RuntimeError(
            f"{issue} 预测结果为空"
        )

    # ----------------------------------------
    # 学习
    # ----------------------------------------

    result = pipeline.learn(
        predictions=predictions,
        actual_numbers=actual_numbers,
        issue=issue,
        draw_date=draw_date,
        top_n=10
    )

    # ????????????????????????????
    pipeline._last_backtest_predictions = predictions

    return predictions, result


# ============================================================
# 主回测
# ============================================================

def run_backtest(
    start_train=200,
    target_count=100,
    force=False,
    db_path=None,
):

    print()
    print(
        "=" * 72
    )

    print(
        "DLT-LAB V5.0 ROLLING BACKTEST"
    )

    print(
        "=" * 72
    )

    # ----------------------------------------
    # 读取数据
    # ----------------------------------------

    df = load_history()

    print(
        f"历史数据: {len(df)} 期"
    )

    print(
        f"最旧期号: {df.iloc[0]['issue']}"
    )

    print(
        f"最新期号: {df.iloc[-1]['issue']}"
    )

    if len(df) <= start_train:

        raise ValueError(
            "历史数据不足以进行滚动回测"
        )

    # ----------------------------------------
    # 确定目标区间
    # ----------------------------------------

    max_possible = len(df) - start_train

    if target_count is None:

        target_count = max_possible

    target_count = min(
        target_count,
        max_possible
    )

    target_start = (
        len(df) - target_count
    )

    # 保证至少有 start_train 期训练
    target_start = max(
        target_start,
        start_train
    )

    target_end = len(df)

    print()
    print(
        f"训练窗口起点: {start_train}"
    )

    print(
        f"目标回测期数: "
        f"{target_end - target_start}"
    )

    print(
        f"目标起始期号: "
        f"{df.iloc[target_start]['issue']}"
    )

    print(
        f"目标结束期号: "
        f"{df.iloc[target_end - 1]['issue']}"
    )

    # ----------------------------------------
    # Pipeline
    # ----------------------------------------

    print()
    print(
        "初始化 V5.0 Pipeline..."
    )

    pipeline = (
        DLTRecommendationPipeline(db_path=db_path)
    )

    print(
        "✓ Pipeline 初始化成功"
    )

    print(
        f"模型数量: "
        f"{len(pipeline.models)}"
    )

    # ----------------------------------------
    # 已有记录
    # ----------------------------------------

    existing_issues = set()

    if not force:

        existing_issues = (
            get_existing_issues(
                pipeline
            )
        )

    print(
        f"已有学习期数: "
        f"{len(existing_issues)}"
    )

    # ----------------------------------------
    # 回测
    # ----------------------------------------

    success = 0
    skipped = 0
    failed = 0

    results = []

    total = (
        target_end - target_start
    )

    for position in range(
        target_start,
        target_end
    ):

        target_row = df.iloc[
            position
        ]

        issue = str(
            target_row["issue"]
        )

        print()
        print(
            "-" * 72
        )

        print(
            f"[{success + skipped + failed + 1}/{total}] "
            f"目标期: {issue}"
        )

        print(
            f"开奖日期: "
            f"{target_row['draw_date'].strftime('%Y-%m-%d')}"
        )

        # ------------------------------------
        # 数据合法性
        # ------------------------------------

        if not validate_row(
            target_row
        ):

            print(
                "❌ 数据非法，跳过"
            )

            failed += 1

            continue

        # ------------------------------------
        # 防止重复学习
        # ------------------------------------

        if (
            not force
            and issue in existing_issues
        ):

            print(
                "⊙ 已存在学习记录，跳过"
            )

            skipped += 1

            continue

        # ------------------------------------
        # 关键：
        # 训练数据只能使用目标期之前的数据
        # ------------------------------------

        train_df = df.iloc[
            :position
        ].copy()

        train_history = build_history(
            train_df
        )

        print(
            f"训练数据: "
            f"{len(train_history)} 期"
        )

        # ------------------------------------
        # 实际开奖号码
        # ------------------------------------

        actual = build_actual_numbers(
            target_row
        )

        print(
            "实际开奖:"
        )

        print(
            f"  前区: "
            f"{actual}"
        )

        print(
            f"  后区: "
            f"{[int(target_row['back1']), int(target_row['back2'])]}"
        )

        # ------------------------------------
        # 预测 + 学习
        # ------------------------------------

        try:

            predictions, result = (
                learn_one_period(
                    pipeline=pipeline,
                    train_history=train_history,
                    target_row=target_row
                )
            )

            print_model_prediction_summary(
                predictions,
                pipeline=pipeline,
            )

            print()
            print(
                "✓ LearningEngine 评价完成"
            )

            # --------------------------------
            # 输出部分评价信息
            # --------------------------------

            if isinstance(
                result,
                dict
            ):

                print(
                    f"评价结果类型: "
                    f"{type(result)}"
                )

                if "model_results" in result:

                    print(
                        f"模型评价数量: "
                        f"{len(result['model_results'])}"
                    )

                if "summary" in result:

                    print(
                        "存在summary"
                    )

            success += 1

            results.append(
                {
                    "issue": issue,
                    "draw_date": (
                        target_row[
                            "draw_date"
                        ].strftime("%Y-%m-%d")
                    ),
                    "success": True,
                }
            )

        except Exception as e:

            failed += 1

            print()
            print(
                f"❌ {issue} 学习失败"
            )

            print(
                f"错误: {e}"
            )

            traceback.print_exc()

    # ========================================================
    # 回测结束
    # ========================================================

    print()
    print(
        "=" * 72
    )

    print(
        "ROLLING BACKTEST COMPLETE"
    )

    print(
        "=" * 72
    )

    print(
        f"成功学习: {success}"
    )

    print(
        f"跳过重复: {skipped}"
    )

    print(
        f"失败:     {failed}"
    )

    # ========================================================
    # 模型分析
    # ========================================================

    print()
    print(
        "=" * 72
    )

    print(
        "MODEL PERFORMANCE ANALYSIS"
    )

    print(
        "=" * 72
    )

    try:

        analysis = (
            pipeline.analyze_models()
        )

        if analysis:

            for name, data in (
                analysis.items()
            ):

                print()
                print(
                    f"[{name}]"
                )

                if isinstance(
                    data,
                    dict
                ):

                    for key, value in (
                        data.items()
                    ):

                        print(
                            f"  {key}: {value}"
                        )

        else:

            print(
                "暂无模型分析数据"
            )

    except Exception as e:

        print(
            f"[WARN] 模型分析失败: {e}"
        )

    # ========================================================
    # 模型排名
    # ========================================================

    print()
    print(
        "=" * 72
    )

    print(
        "MODEL RANKING"
    )

    print(
        "=" * 72
    )

    try:

        ranking = (
            pipeline.rank_models(
                metric="average_f1"
            )
        )

        if ranking:

            for index, item in enumerate(
                ranking,
                1
            ):

                print(
                    f"{index:02d}. {item}"
                )

        else:

            print(
                "暂无排名数据"
            )

    except Exception as e:

        print(
            f"[WARN] 模型排名失败: {e}"
        )

    # ========================================================
    # Adaptive Weight
    # ========================================================

    print()
    print(
        "=" * 72
    )

    print(
        "ADAPTIVE WEIGHT"
    )

    print(
        "=" * 72
    )

    try:

        weights = _calculate_backtest_adaptive_weights(
            pipeline,
            getattr(
                pipeline,
                "_last_backtest_predictions",
                {},
            ),
        )

        if weights:

            total_weight = sum(
                weights.values()
            )

            for name, weight in (
                weights.items()
            ):

                print(
                    f"{name:<16}"
                    f"{weight:.8f}"
                )

            print()
            print(
                f"权重总和: "
                f"{total_weight:.8f}"
            )

            pipeline.last_weights = (
                weights
            )

        else:

            print(
                "暂无动态权重"
            )

    except Exception as e:

        print(
            f"[WARN] AdaptiveWeight失败: {e}"
        )

    # ========================================================
    # Learning Status
    # ========================================================

    print()
    print(
        "=" * 72
    )

    print(
        "LEARNING STATUS"
    )

    print(
        "=" * 72
    )

    try:

        print(
            pipeline.learning_status()
        )

    except Exception as e:

        print(
            f"[WARN] 获取学习状态失败: {e}"
        )

    # ========================================================
    # Repository Status
    # ========================================================

    print()
    print(
        "=" * 72
    )

    print(
        "REPOSITORY STATUS"
    )

    print(
        "=" * 72
    )

    try:

        print(
            pipeline.repository_status()
        )

    except Exception as e:

        print(
            f"[WARN] 获取Repository状态失败: {e}"
        )

    print()
    print(
        "=" * 72
    )

    print(
        "V5.0 LEARNING FINISHED"
    )

    print(
        "=" * 72
    )

    return pipeline


# ============================================================
# CLI
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "DLT-LAB V5.0 "
            "滚动历史回测学习"
        )
    )

    parser.add_argument(
        "--start-train",
        type=int,
        default=200,
        help=(
            "最少训练历史期数，"
            "默认200"
        )
    )

    parser.add_argument(
        "--count",
        type=int,
        default=100,
        help=(
            "回测最近多少期，"
            "默认100"
        )
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help=(
            "强制重新学习已经存在的期号"
        )
    )

    parser.add_argument(
        "--db-path",
        type=str,
        default=None,
        help="????????????????????",
    )

    args = parser.parse_args()

    try:

        run_backtest(
            start_train=args.start_train,
            target_count=args.count,
            force=args.force,
            db_path=args.db_path,
        )

    except KeyboardInterrupt:

        print()
        print(
            "用户中断"
        )

        sys.exit(1)

    except Exception as e:

        print()
        print(
            "=" * 72
        )

        print(
            "V5.0 LEARNING ERROR"
        )

        print(
            "=" * 72
        )

        print(
            str(e)
        )

        traceback.print_exc()

        sys.exit(1)


if __name__ == "__main__":

    main()