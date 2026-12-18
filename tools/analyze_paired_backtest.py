
from __future__ import annotations

import argparse
import math
from pathlib import Path

import pandas as pd
from scipy import stats


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "backtest_window_comparison"

RUNS = {
    "old_500": BASE / "run_20261022_005644_768341" / "period_results.csv",
    "old_400": BASE / "run_20261022_012227_801937" / "period_results.csv",
    "new_500": BASE / "run_20261022_015903_322581" / "period_results.csv",
    "new_400": BASE / "run_20261022_021956_096169" / "period_results.csv",
}

METRICS = [
    "model_mean_front_hits_per_ticket",
    "model_mean_back_hits_per_ticket",
    "model_mean_total_hits_per_ticket",
    "model_draw_any_front_3plus",
    "model_draw_any_front_4plus",
    "model_draw_any_back_1plus",
    "model_draw_any_back_2plus",
]

OUTPUT = BASE / "paired_analysis"


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"找不到文件：{path}")

    df = pd.read_csv(path, dtype={"issue": str})
    required = {"window", "issue", *METRICS}
    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"{path}\n缺少必要列：{sorted(missing)}"
        )

    df["window"] = df["window"].astype(str)
    df["issue"] = df["issue"].astype(str).str.strip()
    df = df[df["status"].astype(str).str.lower().isin(
        ["success", "ok", "completed"]
    )].copy() if "status" in df.columns else df.copy()

    if df.duplicated(["window", "issue"]).any():
        duplicates = df.loc[
            df.duplicated(["window", "issue"], keep=False),
            ["window", "issue"],
        ]
        raise ValueError(
            f"{path} 存在重复开奖期：\n{duplicates.head(20)}"
        )

    for metric in METRICS:
        df[metric] = pd.to_numeric(df[metric], errors="coerce")

    return df


def paired_summary(old: pd.Series, new: pd.Series) -> dict:
    pair = pd.concat(
        [old.rename("old"), new.rename("new")],
        axis=1,
    ).dropna()

    n = len(pair)
    if n == 0:
        return {"n": 0}

    delta = pair["new"] - pair["old"]
    mean_delta = float(delta.mean())
    sd = float(delta.std(ddof=1)) if n > 1 else float("nan")

    if n > 1 and math.isfinite(sd):
        se = sd / math.sqrt(n)
        critical = float(stats.t.ppf(0.975, df=n - 1))
        ci_low = mean_delta - critical * se
        ci_high = mean_delta + critical * se
    else:
        ci_low = float("nan")
        ci_high = float("nan")

    nonzero = delta[delta != 0]
    if len(nonzero) > 0:
        try:
            wilcoxon_p = float(
                stats.wilcoxon(
                    delta,
                    alternative="two-sided",
                    zero_method="wilcox",
                ).pvalue
            )
        except ValueError:
            wilcoxon_p = float("nan")
    else:
        wilcoxon_p = 1.0

    return {
        "n": n,
        "old_mean": float(pair["old"].mean()),
        "new_mean": float(pair["new"].mean()),
        "mean_delta_new_minus_old": mean_delta,
        "delta_ci95_low": float(ci_low),
        "delta_ci95_high": float(ci_high),
        "positive_periods": int((delta > 0).sum()),
        "equal_periods": int((delta == 0).sum()),
        "negative_periods": int((delta < 0).sum()),
        "wilcoxon_p": wilcoxon_p,
    }


def analyze_pair(
    label: str,
    old: pd.DataFrame,
    new: pd.DataFrame,
) -> tuple[list[dict], dict]:
    keys = ["window", "issue"]

    old_keys = set(map(tuple, old[keys].to_numpy()))
    new_keys = set(map(tuple, new[keys].to_numpy()))

    old_only = sorted(old_keys - new_keys)
    new_only = sorted(new_keys - old_keys)

    if old_only or new_only:
        raise ValueError(
            f"{label} 的开奖期集合不一致：\n"
            f"旧版独有 {len(old_only)} 期，示例：{old_only[:10]}\n"
            f"新版独有 {len(new_only)} 期，示例：{new_only[:10]}"
        )

    merged = old.merge(
        new,
        on=keys,
        suffixes=("_old", "_new"),
        validate="one_to_one",
    )

    detail_rows = []
    summary_rows = []

    for metric in METRICS:
        old_col = f"{metric}_old"
        new_col = f"{metric}_new"

        result = paired_summary(
            merged[old_col],
            merged[new_col],
        )

        summary_rows.append({
            "comparison": label,
            "window": merged["window"].iloc[0],
            "metric": metric,
            **result,
        })

        for _, row in merged.iterrows():
            old_value = row[old_col]
            new_value = row[new_col]
            if pd.isna(old_value) or pd.isna(new_value):
                continue

            detail_rows.append({
                "comparison": label,
                "window": row["window"],
                "issue": row["issue"],
                "metric": metric,
                "old_value": float(old_value),
                "new_value": float(new_value),
                "delta_new_minus_old": float(new_value - old_value),
            })

    print()
    print("=" * 88)
    print(f"配对比较：{label}")
    print(f"配对开奖期数：{len(merged)}")
    print("开奖期集合一致：True")
    print("=" * 88)

    for item in summary_rows:
        print(
            f"{item['metric']}\n"
            f"  旧版均值={item['old_mean']:.6f}  "
            f"新版均值={item['new_mean']:.6f}  "
            f"配对差值={item['mean_delta_new_minus_old']:+.6f}\n"
            f"  95% CI=[{item['delta_ci95_low']:.6f}, "
            f"{item['delta_ci95_high']:.6f}]  "
            f"正/平/负={item['positive_periods']}/"
            f"{item['equal_periods']}/{item['negative_periods']}  "
            f"Wilcoxon p={item['wilcoxon_p']:.6g}"
        )

    return detail_rows, summary_rows


def main() -> int:
    parser = argparse.ArgumentParser(
        description="比较旧版与新版大乐透回测的逐期开奖配对结果"
    )
    parser.add_argument(
        "--output",
        default=str(OUTPUT),
        help="输出目录",
    )
    args = parser.parse_args()

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    frames = {name: read_csv(path) for name, path in RUNS.items()}

    detail_all = []
    summary_all = []

    pairs = [
        ("500期窗口：旧版500 vs 新版500", "old_500", "new_500"),
        ("500期窗口：旧版400 vs 新版400", "old_400", "new_400"),
    ]

    for label, old_name, new_name in pairs:
        details, summaries = analyze_pair(
            label,
            frames[old_name],
            frames[new_name],
        )
        detail_all.extend(details)
        summary_all.extend(summaries)

    detail_df = pd.DataFrame(detail_all)
    summary_df = pd.DataFrame(summary_all)

    detail_path = output_dir / "paired_detail.csv"
    summary_path = output_dir / "paired_summary.csv"

    detail_df.to_csv(detail_path, index=False, encoding="utf-8-sig")
    summary_df.to_csv(summary_path, index=False, encoding="utf-8-sig")

    print()
    print("=" * 88)
    print("配对分析完成")
    print(f"汇总：{summary_path}")
    print(f"明细：{detail_path}")
    print("本脚本只读取 CSV，不修改推荐代码或学习数据库。")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
