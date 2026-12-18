
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pandas as pd
from scipy import stats


# ============================================================
# 路径配置
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

INPUT_FILES = {
    "diversity_500_targets": (
        ROOT
        / "data"
        / "backtest_window_comparison"
        / "run_20261022_015903_322581"
        / "period_results.csv"
    ),
    "diversity_400_targets": (
        ROOT
        / "data"
        / "backtest_window_comparison"
        / "run_20261022_021956_096169"
        / "period_results.csv"
    ),
}

OUTPUT_DIR = (
    ROOT
    / "data"
    / "backtest_window_comparison"
    / "theoretical_random_baseline_analysis"
)

EXPECTED_TICKETS = 10
CONFIDENCE_LEVEL = 0.95


# ============================================================
# 理论随机基线
# ============================================================

# 前区：从 35 个号码中选 5 个；开奖号码也是 5 个
THEORETICAL_FRONT_MEAN = 5 * 5 / 35

# 后区：从 12 个号码中选 2 个；开奖号码也是 2 个
THEORETICAL_BACK_MEAN = 2 * 2 / 12

THEORETICAL_TOTAL_MEAN = (
    THEORETICAL_FRONT_MEAN + THEORETICAL_BACK_MEAN
)


def hypergeom_hit_probability(
    population: int,
    winning_count: int,
    selected_count: int,
    min_hits: int,
) -> float:
    """超几何分布：单注至少命中 min_hits 个的概率。"""

    denominator = math.comb(population, selected_count)
    probability = 0.0

    for hits in range(min_hits, min(winning_count, selected_count) + 1):
        probability += (
            math.comb(winning_count, hits)
            * math.comb(
                population - winning_count,
                selected_count - hits,
            )
            / denominator
        )

    return probability


def build_theoretical_probabilities() -> dict[str, float]:
    """
    计算随机单注及 10 注组合的理论概率。

    组合概率使用 10 注独立随机生成的近似模型：
    P(至少一注成功) = 1 - (1-p)^10。
    如果选号器强制禁止重复整注，组合概率会略有差异。
    """

    single_ticket_probabilities = {
        "draw_any_front_3plus": hypergeom_hit_probability(
            35, 5, 5, 3
        ),
        "draw_any_front_4plus": hypergeom_hit_probability(
            35, 5, 5, 4
        ),
        "draw_any_back_1plus": hypergeom_hit_probability(
            12, 2, 2, 1
        ),
        "draw_any_back_2plus": hypergeom_hit_probability(
            12, 2, 2, 2
        ),
    }

    return {
        metric: 1 - (1 - probability) ** EXPECTED_TICKETS
        for metric, probability in single_ticket_probabilities.items()
    }


THEORETICAL_BINARY = build_theoretical_probabilities()


# ============================================================
# 统计辅助函数
# ============================================================

def wilson_interval(
    successes: int,
    total: int,
    confidence: float = CONFIDENCE_LEVEL,
) -> tuple[float, float]:
    """二项比例的 Wilson 置信区间。"""

    if total <= 0:
        return float("nan"), float("nan")

    z = stats.norm.ppf(1 - (1 - confidence) / 2)
    proportion = successes / total
    denominator = 1 + z * z / total

    center = (
        proportion + z * z / (2 * total)
    ) / denominator

    margin = (
        z
        * math.sqrt(
            proportion * (1 - proportion) / total
            + z * z / (4 * total * total)
        )
        / denominator
    )

    return center - margin, center + margin


def mean_confidence_interval(
    values: pd.Series,
    confidence: float = CONFIDENCE_LEVEL,
) -> tuple[float, float]:
    """均值的双侧 t 置信区间。"""

    data = pd.to_numeric(values, errors="coerce").dropna()

    if len(data) < 2:
        return float("nan"), float("nan")

    mean = float(data.mean())
    standard_error = float(stats.sem(data))

    if standard_error == 0:
        return mean, mean

    critical_value = stats.t.ppf(
        1 - (1 - confidence) / 2,
        df=len(data) - 1,
    )

    return (
        mean - critical_value * standard_error,
        mean + critical_value * standard_error,
    )


def safe_wilcoxon_against_constant(
    values: pd.Series,
    theoretical_value: float,
) -> float:
    """单样本 Wilcoxon 符号秩检验。"""

    data = (
        pd.to_numeric(values, errors="coerce").dropna()
        - theoretical_value
    )

    if data.empty or (data == 0).all():
        return 1.0

    try:
        result = stats.wilcoxon(
            data,
            alternative="two-sided",
            method="auto",
        )
        return float(result.pvalue)
    except ValueError:
        return 1.0


def holm_adjust(p_values: list[float]) -> list[float]:
    """Holm-Bonferroni 多重检验校正。"""

    count = len(p_values)
    if count == 0:
        return []

    order = sorted(
        range(count),
        key=lambda index: p_values[index],
    )

    adjusted = [1.0] * count
    running_max = 0.0

    for rank, index in enumerate(order):
        candidate = min(
            1.0,
            (count - rank) * p_values[index],
        )
        running_max = max(running_max, candidate)
        adjusted[index] = running_max

    return adjusted


def normalize_status(frame: pd.DataFrame) -> pd.DataFrame:
    """保留成功回测，并检查必要字段。"""

    if "status" in frame.columns:
        accepted = {"success", "ok", "completed"}
        status = frame["status"].astype(str).str.strip().str.lower()
        frame = frame.loc[status.isin(accepted)].copy()

    if "model_ticket_count" in frame.columns:
        frame = frame.loc[
            pd.to_numeric(
                frame["model_ticket_count"], errors="coerce"
            ) == EXPECTED_TICKETS
        ].copy()

    return frame


# ============================================================
# 分析逻辑
# ============================================================

MEAN_METRICS = {
    "model_mean_front_hits_per_ticket": (
        "mean_front_hits",
        THEORETICAL_FRONT_MEAN,
    ),
    "model_mean_back_hits_per_ticket": (
        "mean_back_hits",
        THEORETICAL_BACK_MEAN,
    ),
    "model_mean_total_hits_per_ticket": (
        "mean_total_hits",
        THEORETICAL_TOTAL_MEAN,
    ),
}

BINARY_METRICS = {
    "model_draw_any_front_3plus": (
        "any_front_3plus",
        THEORETICAL_BINARY["draw_any_front_3plus"],
    ),
    "model_draw_any_front_4plus": (
        "any_front_4plus",
        THEORETICAL_BINARY["draw_any_front_4plus"],
    ),
    "model_draw_any_back_1plus": (
        "any_back_1plus",
        THEORETICAL_BINARY["draw_any_back_1plus"],
    ),
    "model_draw_any_back_2plus": (
        "any_back_2plus",
        THEORETICAL_BINARY["draw_any_back_2plus"],
    ),
}


def analyze_group(
    frame: pd.DataFrame,
    run_name: str,
    window: Any,
) -> list[dict[str, Any]]:
    """分析某个回测数据集、某个训练窗口。"""

    rows: list[dict[str, Any]] = []
    group = frame.loc[frame["window"] == window].copy()

    for source_column, (metric, theoretical) in MEAN_METRICS.items():
        if source_column not in group.columns:
            continue

        values = pd.to_numeric(
            group[source_column], errors="coerce"
        ).dropna()

        if values.empty:
            continue

        lower, upper = mean_confidence_interval(values)

        rows.append({
            "run": run_name,
            "window": window,
            "metric": metric,
            "metric_type": "mean",
            "n": len(values),
            "model_value": float(values.mean()),
            "theoretical_value": theoretical,
            "difference": float(values.mean() - theoretical),
            "ci_lower": lower,
            "ci_upper": upper,
            "p_value": safe_wilcoxon_against_constant(
                values, theoretical
            ),
            "test": "one-sample Wilcoxon",
        })

    for source_column, (metric, theoretical) in BINARY_METRICS.items():
        if source_column not in group.columns:
            continue

        values = pd.to_numeric(
            group[source_column], errors="coerce"
        ).dropna()

        if values.empty:
            continue

        # 兼容 CSV 中的 0/1 或布尔值。
        values = values.clip(0, 1).round().astype(int)
        successes = int(values.sum())
        total = len(values)
        observed = successes / total
        lower, upper = wilson_interval(successes, total)

        test_result = stats.binomtest(
            successes,
            n=total,
            p=theoretical,
            alternative="two-sided",
        )

        rows.append({
            "run": run_name,
            "window": window,
            "metric": metric,
            "metric_type": "probability",
            "n": total,
            "model_value": observed,
            "theoretical_value": theoretical,
            "difference": observed - theoretical,
            "ci_lower": lower,
            "ci_upper": upper,
            "p_value": float(test_result.pvalue),
            "test": "exact one-sample binomial",
        })

    return rows


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    all_results: list[dict[str, Any]] = []
    input_report: list[dict[str, Any]] = []

    for run_name, csv_path in INPUT_FILES.items():
        if not csv_path.exists():
            print(f"[跳过] 找不到输入文件：{csv_path}")
            continue

        frame = pd.read_csv(csv_path)
        frame = normalize_status(frame)

        if "window" not in frame.columns:
            print(f"[跳过] 文件缺少 window 字段：{csv_path}")
            continue

        input_report.append({
            "run": run_name,
            "file": str(csv_path),
            "successful_rows": len(frame),
            "windows": ",".join(
                str(value)
                for value in sorted(
                    frame["window"].dropna().unique()
                )
            ),
        })

        for window in sorted(frame["window"].dropna().unique()):
            all_results.extend(
                analyze_group(frame, run_name, window)
            )

    if not all_results:
        raise SystemExit(
            "没有生成分析结果。请检查输入文件路径、字段名和 status。"
        )

    results = pd.DataFrame(all_results)

    # 每组回测数据集内，对所有窗口、所有指标统一做 Holm 校正。
    # 这比仅在单一窗口内校正更保守。
    results["p_holm_within_run"] = float("nan")

    for run_name in results["run"].unique():
        mask = results["run"] == run_name
        raw_p = results.loc[mask, "p_value"].astype(float).tolist()
        results.loc[mask, "p_holm_within_run"] = holm_adjust(raw_p)

    results["significant_raw_0_05"] = results["p_value"] < 0.05
    results["significant_holm_0_05"] = (
        results["p_holm_within_run"] < 0.05
    )

    results_path = OUTPUT_DIR / "theoretical_baseline_summary.csv"
    results.to_csv(results_path, index=False, encoding="utf-8-sig")

    input_path = OUTPUT_DIR / "input_file_report.csv"
    pd.DataFrame(input_report).to_csv(
        input_path, index=False, encoding="utf-8-sig"
    )

    theoretical_rows = [
        {
            "metric": "mean_front_hits_per_ticket",
            "theoretical_value": THEORETICAL_FRONT_MEAN,
            "calculation": "5 * 5 / 35",
        },
        {
            "metric": "mean_back_hits_per_ticket",
            "theoretical_value": THEORETICAL_BACK_MEAN,
            "calculation": "2 * 2 / 12",
        },
        {
            "metric": "mean_total_hits_per_ticket",
            "theoretical_value": THEORETICAL_TOTAL_MEAN,
            "calculation": "front expectation + back expectation",
        },
    ]

    for metric, probability in THEORETICAL_BINARY.items():
        theoretical_rows.append({
            "metric": metric,
            "theoretical_value": probability,
            "calculation": (
                "1 - (1 - single_ticket_probability)^10"
            ),
        })

    theoretical_path = OUTPUT_DIR / "theoretical_values.csv"
    pd.DataFrame(theoretical_rows).to_csv(
        theoretical_path, index=False, encoding="utf-8-sig"
    )

    pd.set_option("display.width", 180)
    pd.set_option("display.max_columns", 20)

    print()
    print("=" * 100)
    print("大乐透理论随机基线检验完成")
    print("=" * 100)
    print(f"输出目录：{OUTPUT_DIR}")
    print(f"结果文件：{results_path}")
    print(f"理论值：  {theoretical_path}")
    print()

    display_columns = [
        "run",
        "window",
        "metric",
        "n",
        "model_value",
        "theoretical_value",
        "difference",
        "ci_lower",
        "ci_upper",
        "p_value",
        "p_holm_within_run",
    ]

    print(results[display_columns].round(6).to_string(index=False))

    print()
    print("说明：")
    print("1. difference = 模型实测值 - 理论随机基线；正数表示高于基线。")
    print("2. 均值指标使用单样本 Wilcoxon 检验；比例指标使用精确二项检验。")
    print("3. 原始 p 值未经多重比较校正；请优先查看 p_holm_within_run。")
    print("4. 95% 置信区间描述实测均值或比例的不确定性。")
    print("5. 训练窗口之间可能使用相同开奖期，不能视为相互独立的重复证据。")
    print("6. 即使某项高于基线，也不等于证明未来预测或奖金收益更好。")


if __name__ == "__main__":
    main()
