import math
from pathlib import Path

import pandas as pd
from scipy import stats


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "backtest_window_comparison"
OUT = BASE / "random_baseline_analysis"

RUNS = {
    "diversity_500_targets": (
        BASE / "run_20261022_015903_322581" / "period_results.csv"
    ),
    "diversity_400_targets": (
        BASE / "run_20261022_021956_096169" / "period_results.csv"
    ),
}

METRICS = {
    "mean_front_hits_per_ticket": (
        "model_mean_front_hits_per_ticket",
        "random_mean_front_hits_per_ticket",
        "continuous",
    ),
    "mean_back_hits_per_ticket": (
        "model_mean_back_hits_per_ticket",
        "random_mean_back_hits_per_ticket",
        "continuous",
    ),
    "mean_total_hits_per_ticket": (
        "model_mean_total_hits_per_ticket",
        "random_mean_total_hits_per_ticket",
        "continuous",
    ),
    "draw_any_front_3plus": (
        "model_draw_any_front_3plus",
        "random_draw_any_front_3plus",
        "binary",
    ),
    "draw_any_front_4plus": (
        "model_draw_any_front_4plus",
        "random_draw_any_front_4plus",
        "binary",
    ),
    "draw_any_back_1plus": (
        "model_draw_any_back_1plus",
        "random_draw_any_back_1plus",
        "binary",
    ),
    "draw_any_back_2plus": (
        "model_draw_any_back_2plus",
        "random_draw_any_back_2plus",
        "binary",
    ),
}


def mean_ci(values):
    values = pd.Series(values, dtype=float).dropna()
    n = len(values)
    mean = float(values.mean()) if n else float("nan")

    if n < 2:
        return mean, float("nan"), float("nan")

    se = stats.sem(values)
    critical = stats.t.ppf(0.975, df=n - 1)
    return mean, mean - critical * se, mean + critical * se


def continuous_test(differences):
    values = pd.Series(differences, dtype=float).dropna()
    if values.empty:
        return float("nan")

    if (values != 0).sum() == 0:
        return 1.0

    try:
        return float(stats.wilcoxon(values, alternative="two-sided").pvalue)
    except ValueError:
        return float("nan")


def binary_test(model, random):
    model = pd.Series(model).astype(int)
    random = pd.Series(random).astype(int)

    model_only = int(((model == 1) & (random == 0)).sum())
    random_only = int(((model == 0) & (random == 1)).sum())
    discordant = model_only + random_only

    if discordant == 0:
        p_value = 1.0
    else:
        p_value = float(
            stats.binomtest(
                model_only, n=discordant, p=0.5,
                alternative="two-sided",
            ).pvalue
        )

    return model_only, random_only, p_value


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summaries = []
    details = []

    for run_name, path in RUNS.items():
        if not path.exists():
            raise FileNotFoundError(f"找不到回测文件：{path}")

        df = pd.read_csv(path, dtype={"issue": str})

        required = {
            "window", "issue", "status",
            "model_ticket_count", "random_ticket_count",
        }
        for model_col, random_col, _ in METRICS.values():
            required.add(model_col)
            required.add(random_col)

        missing = required - set(df.columns)
        if missing:
            raise ValueError(
                f"{path.name} 缺少字段：{sorted(missing)}"
            )

        df = df[df["status"].astype(str).str.lower().isin(
            ["success", "ok", "completed"]
        )].copy()

        df["model_ticket_count"] = pd.to_numeric(
            df["model_ticket_count"], errors="coerce"
        )
        df["random_ticket_count"] = pd.to_numeric(
            df["random_ticket_count"], errors="coerce"
        )

        valid_count = (
            (df["model_ticket_count"] == 10)
            & (df["random_ticket_count"] == 10)
        )
        excluded = int((~valid_count).sum())
        df = df[valid_count].copy()

        if df.empty:
            raise ValueError(f"{run_name} 没有每期双方均为 10 注的有效记录")

        if df.duplicated(["window", "issue"]).any():
            raise ValueError(
                f"{run_name} 存在重复的 window + issue，停止分析"
            )

        for metric_name, (model_col, random_col, kind) in METRICS.items():
            df[model_col] = pd.to_numeric(df[model_col], errors="coerce")
            df[random_col] = pd.to_numeric(df[random_col], errors="coerce")

        print()
        print("=" * 88)
        print(f"回测组：{run_name}")
        print(f"文件：{path}")
        print(f"成功且双方均为 10 注的总记录数：{len(df)}")
        print(f"因注数不符排除的记录数：{excluded}")
        print("=" * 88)

        for window, group in df.groupby("window", sort=True):
            print()
            print("-" * 88)
            print(f"训练窗口：{window}；配对开奖期数：{len(group)}")
            print("-" * 88)

            for metric_name, (model_col, random_col, kind) in METRICS.items():
                pair = group[["issue", model_col, random_col]].dropna()
                if pair.empty:
                    continue

                model = pair[model_col].astype(float)
                random = pair[random_col].astype(float)
                diff = model - random

                avg_model, _, _ = mean_ci(model)
                avg_random, _, _ = mean_ci(random)
                avg_diff, ci_low, ci_high = mean_ci(diff)

                positive = int((diff > 0).sum())
                equal = int((diff == 0).sum())
                negative = int((diff < 0).sum())

                if kind == "binary":
                    model_only, random_only, p_value = binary_test(
                        model.astype(int), random.astype(int)
                    )
                    test_name = "McNemar精确二项检验"
                else:
                    model_only = None
                    random_only = None
                    p_value = continuous_test(diff)
                    test_name = "Wilcoxon配对符号秩检验"

                record = {
                    "run": run_name,
                    "window": window,
                    "metric": metric_name,
                    "n": len(pair),
                    "model_mean": avg_model,
                    "random_mean": avg_random,
                    "difference_model_minus_random": avg_diff,
                    "ci95_low": ci_low,
                    "ci95_high": ci_high,
                    "model_better_periods": positive,
                    "equal_periods": equal,
                    "random_better_periods": negative,
                    "model_only_success": model_only,
                    "random_only_success": random_only,
                    "test": test_name,
                    "p_value": p_value,
                }
                summaries.append(record)

                for row in pair.itertuples(index=False, name=None):
                    issue, model_value, random_value = row
                    details.append({
                        "run": run_name,
                        "window": window,
                        "issue": issue,
                        "metric": metric_name,
                        "model_value": model_value,
                        "random_value": random_value,
                        "difference": model_value - random_value,
                    })

                print(f"\n{metric_name}")
                print(
                    f"  新版均值={avg_model:.6f}  "
                    f"随机均值={avg_random:.6f}  "
                    f"差值={avg_diff:+.6f}"
                )
                print(
                    f"  差值95% CI=[{ci_low:.6f}, {ci_high:.6f}]"
                )
                print(
                    f"  新版较好/相同/随机较好="
                    f"{positive}/{equal}/{negative}"
                )
                if kind == "binary":
                    print(
                        f"  仅新版成功={model_only}  "
                        f"仅随机成功={random_only}"
                    )
                print(f"  {test_name} p={p_value:.6g}")

    summary_path = OUT / "random_baseline_summary.csv"
    detail_path = OUT / "random_baseline_detail.csv"

    pd.DataFrame(summaries).to_csv(
        summary_path, index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(details).to_csv(
        detail_path, index=False, encoding="utf-8-sig"
    )

    print()
    print("=" * 88)
    print("随机基线对照完成")
    print(f"汇总：{summary_path}")
    print(f"明细：{detail_path}")
    print("本脚本只读取原始回测 CSV，不修改推荐代码或学习数据库。")
    print("=" * 88)


if __name__ == "__main__":
    main()
