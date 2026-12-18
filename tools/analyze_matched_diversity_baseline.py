
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import pandas as pd
from scipy import stats


ROOT = Path(__file__).resolve().parents[1]

RUNS = {
    "diversity_500_targets": (
        ROOT / "data" / "backtest_window_comparison"
        / "run_20261022_015903_322581" / "period_results.csv"
    ),
    "diversity_400_targets": (
        ROOT / "data" / "backtest_window_comparison"
        / "run_20261022_021956_096169" / "period_results.csv"
    ),
}

HISTORY_PATH = ROOT / "data" / "dlt_history_full.csv"

OUTPUT_DIR = (
    ROOT / "data" / "backtest_window_comparison"
    / "matched_diversity_baseline_analysis"
)

SEED = 20261021
REPEATS = 100
CANDIDATE_POOL_SIZE = 100
CONFIDENCE = 0.95
ACCEPTED_STATUS = {"success", "ok", "completed"}

METRICS = [
    "mean_front_hits",
    "mean_back_hits",
    "mean_total_hits",
    "any_front_3plus",
    "any_front_4plus",
    "any_back_1plus",
    "any_back_2plus",
    "unique_front_numbers",
    "unique_back_numbers",
    "max_front_overlap",
]


def normalize_issue(value: Any) -> str:
    text = str(value).strip()
    try:
        return str(int(float(text)))
    except (TypeError, ValueError):
        return text


def issue_seed(issue: str) -> int:
    """将期号稳定地转换为整数种子组成部分。"""
    try:
        return int(issue)
    except (TypeError, ValueError):
        result = 0
        for char in issue:
            result = (result * 131 + ord(char)) % 2_147_483_647
        return result


def valid_ticket(
    front: Any,
    back: Any,
) -> tuple[list[int], list[int]] | None:
    try:
        f = sorted(int(n) for n in front)
        b = sorted(int(n) for n in back)
    except (TypeError, ValueError):
        return None

    if len(f) != 5 or len(set(f)) != 5:
        return None
    if any(n < 1 or n > 35 for n in f):
        return None

    if len(b) != 2 or len(set(b)) != 2:
        return None
    if any(n < 1 or n > 12 for n in b):
        return None

    return f, b


def parse_model_tickets(
    value: Any,
) -> list[tuple[list[int], list[int]]]:
    try:
        decoded = json.loads(value) if isinstance(value, str) else value
    except (json.JSONDecodeError, TypeError):
        return []

    if not isinstance(decoded, list):
        return []

    tickets = []
    seen = set()

    for item in decoded:
        if not isinstance(item, dict):
            continue

        ticket = valid_ticket(item.get("front"), item.get("back"))
        if ticket is None:
            continue

        front, back = ticket
        identity = (tuple(front), tuple(back))

        if identity in seen:
            continue

        seen.add(identity)
        tickets.append((front, back))

    return tickets


def make_random_pool(
    rng: random.Random,
    count: int,
) -> list[tuple[list[int], list[int]]]:
    """生成指定数量的整注不重复随机组合。"""
    tickets = []
    seen = set()

    while len(tickets) < count:
        front = sorted(rng.sample(range(1, 36), 5))
        back = sorted(rng.sample(range(1, 13), 2))
        identity = (tuple(front), tuple(back))

        if identity in seen:
            continue

        seen.add(identity)
        tickets.append((front, back))

    return tickets


def select_diverse(
    candidates: list[tuple[list[int], list[int]]],
    count: int,
    initial_cap: int = 2,
) -> tuple[list[tuple[list[int], list[int]]], int]:
    """
    复现推荐引擎的贪心筛选规则：
    前区交集上限依次为 2、3、4、5。
    每次放宽都从候选池开头重新筛选。
    """
    if count <= 0:
        return [], initial_cap

    unique = []
    seen = set()

    for front, back in candidates:
        identity = (tuple(front), tuple(back))
        if identity not in seen:
            seen.add(identity)
            unique.append((front, back))

    for cap in range(initial_cap, 6):
        chosen = []
        chosen_fronts = []

        for ticket in unique:
            current = set(ticket[0])

            if any(
                len(current & previous) > cap
                for previous in chosen_fronts
            ):
                continue

            chosen.append(ticket)
            chosen_fronts.append(current)

            if len(chosen) >= count:
                return chosen, cap

    return unique[:count], 5


def evaluate(
    tickets: list[tuple[list[int], list[int]]],
    actual_front: list[int],
    actual_back: list[int],
) -> dict[str, float]:
    if not tickets:
        raise ValueError("不能评估空的投注组合")

    winning_front = set(actual_front)
    winning_back = set(actual_back)

    front_hits = [
        len(set(front) & winning_front)
        for front, _ in tickets
    ]
    back_hits = [
        len(set(back) & winning_back)
        for _, back in tickets
    ]

    return {
        "mean_front_hits": sum(front_hits) / len(front_hits),
        "mean_back_hits": sum(back_hits) / len(back_hits),
        "mean_total_hits": (
            sum(front_hits) + sum(back_hits)
        ) / len(tickets),
        "any_front_3plus": float(any(x >= 3 for x in front_hits)),
        "any_front_4plus": float(any(x >= 4 for x in front_hits)),
        "any_back_1plus": float(any(x >= 1 for x in back_hits)),
        "any_back_2plus": float(any(x >= 2 for x in back_hits)),
        "unique_front_numbers": float(
            len({n for front, _ in tickets for n in front})
        ),
        "unique_back_numbers": float(
            len({n for _, back in tickets for n in back})
        ),
        "max_front_overlap": float(
            max(
                (
                    len(set(tickets[i][0]) & set(tickets[j][0]))
                    for i in range(len(tickets))
                    for j in range(i + 1, len(tickets))
                ),
                default=0,
            )
        ),
    }


def load_history() -> dict[str, tuple[list[int], list[int]]]:
    if not HISTORY_PATH.exists():
        raise FileNotFoundError(f"历史数据不存在：{HISTORY_PATH}")

    history = pd.read_csv(HISTORY_PATH, dtype={"issue": str})

    required = [
        "issue",
        "front1", "front2", "front3", "front4", "front5",
        "back1", "back2",
    ]
    missing = [column for column in required if column not in history.columns]

    if missing:
        raise ValueError(f"历史数据缺少字段：{missing}")

    draws = {}

    for _, row in history.iterrows():
        issue = normalize_issue(row["issue"])

        try:
            front = sorted(int(row[f"front{i}"]) for i in range(1, 6))
            back = sorted(int(row[f"back{i}"]) for i in range(1, 3))
        except (TypeError, ValueError):
            continue

        if (
            len(set(front)) != 5
            or any(n < 1 or n > 35 for n in front)
            or len(set(back)) != 2
            or any(n < 1 or n > 12 for n in back)
        ):
            continue

        draws[issue] = (front, back)

    return draws


def mean_ci(values: list[float]) -> tuple[float, float]:
    """基于独立开奖期号的配对差值计算双侧 t 置信区间。"""
    series = (
        pd.Series(values, dtype=float)
        .replace([float("inf"), float("-inf")], float("nan"))
        .dropna()
    )

    if len(series) < 2:
        return float("nan"), float("nan")

    mean = float(series.mean())
    sem = float(stats.sem(series))

    if not pd.notna(sem):
        return float("nan"), float("nan")

    if sem == 0:
        # 全部差值为零：置信区间为 [0, 0]。
        # 非零常数差值：样本方差为零，无法进行常规 t 区间推断。
        if mean == 0:
            return 0.0, 0.0
        return float("nan"), float("nan")

    critical = float(
        stats.t.ppf(
            1 - (1 - CONFIDENCE) / 2,
            len(series) - 1,
        )
    )

    if not pd.notna(critical):
        return float("nan"), float("nan")

    return mean - critical * sem, mean + critical * sem


def paired_p_value(differences: list[float]) -> float:
    """
    对每期开奖的配对差值做双侧单样本 t 检验。

    每期开奖先对随机重复取平均，再以开奖期号作为独立样本。
    非零常数差值无法估计样本方差，因此返回 NaN，而非人为赋值 0。
    """
    values = (
        pd.Series(differences, dtype=float)
        .replace([float("inf"), float("-inf")], float("nan"))
        .dropna()
    )

    if len(values) < 2:
        return float("nan")

    if (values == 0).all():
        return 1.0

    if (values == values.iloc[0]).all():
        return float("nan")

    result = stats.ttest_1samp(
        values.to_numpy(),
        popmean=0.0,
        alternative="two-sided",
    )

    p_value = float(result.pvalue)

    if not pd.notna(p_value):
        return float("nan")

    if not 0.0 <= p_value <= 1.0:
        return float("nan")

    return p_value



def holm_adjust(values: list[float]) -> list[float]:
    """
    Holm-Bonferroni 多重比较校正。

    仅校正合法的 p 值；无效值保留 NaN，
    不让无效值影响其他有效检验的校正结果。
    """
    if not values:
        return []

    result = [float("nan")] * len(values)
    valid_values: list[tuple[int, float]] = []

    for index, value in enumerate(values):
        try:
            p_value = float(value)
        except (TypeError, ValueError, OverflowError):
            continue

        if pd.notna(p_value) and 0.0 <= p_value <= 1.0:
            valid_values.append((index, p_value))

    if not valid_values:
        return result

    valid_values.sort(key=lambda item: item[1])

    valid_count = len(valid_values)
    running = 0.0

    for rank, (index, p_value) in enumerate(valid_values):
        adjusted = min(
            1.0,
            (valid_count - rank) * p_value,
        )
        running = max(running, adjusted)
        result[index] = running

    return result

def get_ticket_count(row: pd.Series, parsed_count: int) -> int | None:
    value = row.get("model_ticket_count", parsed_count)

    try:
        recorded_count = int(value)
    except (TypeError, ValueError, OverflowError):
        return None

    if recorded_count != parsed_count:
        return None

    return recorded_count


def make_random_portfolios(
    issue: str,
    count: int,
    repeat: int,
) -> tuple[
    list[tuple[list[int], list[int]]],
    list[tuple[list[int], list[int]]],
    int,
]:
    """
    每一期、每一注数、每一次重复生成两组随机组合。

    关键：种子不包含训练窗口，因此同一期、相同注数和
    相同 repeat 在不同训练窗口中复用完全相同的随机对照。
    """
    base = SEED + issue_seed(issue) * 1_000_003 + count * 10_007
    base += repeat * 100_000_007

    pool_size = max(count, CANDIDATE_POOL_SIZE)

    ordinary_rng = random.Random(base + 101)
    ordinary_pool = make_random_pool(ordinary_rng, pool_size)
    ordinary_tickets = ordinary_pool[:count]

    diverse_rng = random.Random(base + 10_000_019)
    diverse_pool = make_random_pool(diverse_rng, pool_size)
    diverse_tickets, used_cap = select_diverse(
        diverse_pool,
        count,
        initial_cap=2,
    )

    if len(ordinary_tickets) != count or len(diverse_tickets) != count:
        raise RuntimeError(
            f"随机组合注数不正确：issue={issue}, count={count}, "
            f"ordinary={len(ordinary_tickets)}, diverse={len(diverse_tickets)}"
        )

    return ordinary_tickets, diverse_tickets, used_cap


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    draws = load_history()

    detail_rows: list[dict[str, Any]] = []
    skipped_rows: list[dict[str, Any]] = []

    # 缓存键不含 window，确保跨训练窗口复用同一期的随机组合。
    random_cache: dict[
        tuple[str, int, int],
        tuple[
            list[tuple[list[int], list[int]]],
            list[tuple[list[int], list[int]]],
            int,
        ],
    ] = {}

    for run_name, csv_path in RUNS.items():
        if not csv_path.exists():
            skipped_rows.append({
                "run": run_name,
                "reason": f"输入文件不存在：{csv_path}",
            })
            continue

        frame = pd.read_csv(csv_path, dtype={"issue": str})

        required_columns = {
            "window", "issue", "model_tickets_json",
        }
        missing = sorted(required_columns - set(frame.columns))

        if missing:
            skipped_rows.append({
                "run": run_name,
                "reason": f"输入文件缺少字段：{missing}",
            })
            continue

        if "status" in frame.columns:
            status = frame["status"].astype(str).str.strip().str.lower()
            frame = frame.loc[status.isin(ACCEPTED_STATUS)].copy()

        frame["issue"] = frame["issue"].map(normalize_issue)

        for _, row in frame.iterrows():
            issue = row["issue"]

            if issue not in draws:
                skipped_rows.append({
                    "run": run_name,
                    "issue": issue,
                    "reason": "历史开奖数据中找不到对应期号",
                })
                continue

            model_tickets = parse_model_tickets(
                row.get("model_tickets_json", "[]")
            )

            if not model_tickets:
                skipped_rows.append({
                    "run": run_name,
                    "issue": issue,
                    "reason": "model_tickets_json 为空或号码不合法",
                })
                continue

            count = get_ticket_count(row, len(model_tickets))

            if count is None or count <= 0:
                skipped_rows.append({
                    "run": run_name,
                    "issue": issue,
                    "reason": "解析后的模型注数与记录注数不一致",
                })
                continue

            try:
                window = int(row["window"])
            except (TypeError, ValueError, OverflowError):
                skipped_rows.append({
                    "run": run_name,
                    "issue": issue,
                    "reason": "window 字段无效",
                })
                continue

            actual_front, actual_back = draws[issue]
            model_metrics = evaluate(
                model_tickets,
                actual_front,
                actual_back,
            )

            for repeat in range(REPEATS):
                cache_key = (issue, count, repeat)

                if cache_key not in random_cache:
                    random_cache[cache_key] = make_random_portfolios(
                        issue,
                        count,
                        repeat,
                    )

                ordinary_tickets, diverse_tickets, used_cap = (
                    random_cache[cache_key]
                )

                ordinary_metrics = evaluate(
                    ordinary_tickets,
                    actual_front,
                    actual_back,
                )
                diverse_metrics = evaluate(
                    diverse_tickets,
                    actual_front,
                    actual_back,
                )

                for metric in METRICS:
                    model_value = model_metrics[metric]
                    ordinary_value = ordinary_metrics[metric]
                    diverse_value = diverse_metrics[metric]

                    detail_rows.append({
                        "run": run_name,
                        "window": window,
                        "issue": issue,
                        "repeat": repeat + 1,
                        "metric": metric,
                        "model_value": model_value,
                        "ordinary_random_value": ordinary_value,
                        "diverse_random_value": diverse_value,
                        "model_minus_ordinary": (
                            model_value - ordinary_value
                        ),
                        "model_minus_diverse": (
                            model_value - diverse_value
                        ),
                        "diverse_used_overlap_cap": used_cap,
                        "model_ticket_count": count,
                    })

    if not detail_rows:
        raise SystemExit(
            "没有可分析记录。请检查输入路径、历史数据期号和推荐记录格式。"
        )

    detail = pd.DataFrame(detail_rows)

    detail_path = OUTPUT_DIR / "matched_diversity_detail.csv"
    detail.to_csv(detail_path, index=False, encoding="utf-8-sig")

    if skipped_rows:
        pd.DataFrame(skipped_rows).to_csv(
            OUTPUT_DIR / "skipped_records.csv",
            index=False,
            encoding="utf-8-sig",
        )

    # --------------------------------------------------------
    # 统计原则：
    # 100 次随机重复不是 100 个独立开奖样本。
    # 先按 run/window/issue 汇总重复结果，再以期号为配对单位
    # 计算差值、置信区间和 Wilcoxon 检验。
    # --------------------------------------------------------
    issue_level = (
        detail.groupby(
            ["run", "window", "issue", "metric"],
            as_index=False,
        )
        .agg(
            model_value=("model_value", "first"),
            ordinary_random_mean=("ordinary_random_value", "mean"),
            diverse_random_mean=("diverse_random_value", "mean"),
            ordinary_random_repeat_sd=("ordinary_random_value", "std"),
            diverse_random_repeat_sd=("diverse_random_value", "std"),
            repeats=("repeat", "nunique"),
            model_ticket_count=("model_ticket_count", "first"),
            mean_diverse_overlap_cap=("diverse_used_overlap_cap", "mean"),
        )
    )

    issue_level["model_minus_ordinary"] = (
        issue_level["model_value"] - issue_level["ordinary_random_mean"]
    )
    issue_level["model_minus_diverse"] = (
        issue_level["model_value"] - issue_level["diverse_random_mean"]
    )

    issue_level_path = OUTPUT_DIR / "matched_diversity_issue_level.csv"
    issue_level.to_csv(
        issue_level_path,
        index=False,
        encoding="utf-8-sig",
    )

    summary_rows: list[dict[str, Any]] = []

    for (run_name, window, metric), group in issue_level.groupby(
        ["run", "window", "metric"]
    ):
        for baseline_name, baseline_column, diff_column, sd_column in [
            (
                "ordinary_random",
                "ordinary_random_mean",
                "model_minus_ordinary",
                "ordinary_random_repeat_sd",
            ),
            (
                "diversity_matched_random",
                "diverse_random_mean",
                "model_minus_diverse",
                "diverse_random_repeat_sd",
            ),
        ]:
            differences = group[diff_column].astype(float).tolist()
            lower, upper = mean_ci(differences)

            valid_differences = (
                pd.Series(differences, dtype=float)
                .replace([float("inf"), float("-inf")], float("nan"))
                .dropna()
            )

            summary_rows.append({
                "run": run_name,
                "window": window,
                "metric": metric,
                "baseline": baseline_name,
                "n_issues": int(len(valid_differences)),
                "repeats_per_issue": int(group["repeats"].min()),
                "model_mean": float(group["model_value"].mean()),
                "baseline_mean": float(group[baseline_column].mean()),
                "mean_difference": float(
                    pd.Series(differences, dtype=float)
                    .replace([float("inf"), float("-inf")], float("nan"))
                    .dropna()
                    .mean()
                ),
                "ci_lower": lower,
                "ci_upper": upper,
                "p_value": paired_p_value(differences),
                "mean_within_issue_repeat_sd": float(
                    group[sd_column].fillna(0).mean()
                ),
                "mean_diverse_overlap_cap": float(
                    group["mean_diverse_overlap_cap"].mean()
                ),
            })

    summary = pd.DataFrame(summary_rows)
    summary["p_holm_within_run_baseline"] = float("nan")

    # 每个 run + baseline 内，对所有指标和窗口统一进行 Holm 校正。
    for (_, _), indexes in summary.groupby(
        ["run", "baseline"]
    ).groups.items():
        indexes = list(indexes)
        adjusted = holm_adjust(
            summary.loc[indexes, "p_value"].astype(float).tolist()
        )
        summary.loc[indexes, "p_holm_within_run_baseline"] = adjusted

    summary["significant_holm_0_05"] = (
        summary["p_holm_within_run_baseline"] < 0.05
    )

    summary_path = OUTPUT_DIR / "matched_diversity_summary.csv"
    summary.to_csv(summary_path, index=False, encoding="utf-8-sig")

    print("=" * 100)
    print("100 次重复的匹配多样性随机基线分析完成")
    print("=" * 100)
    print(f"每期随机重复次数：{REPEATS}")
    print(f"候选池大小：{CANDIDATE_POOL_SIZE}")
    print(f"重复明细：{detail_path}")
    print(f"按期汇总：{issue_level_path}")
    print(f"统计汇总：{summary_path}")

    if skipped_rows:
        print(
            f"跳过记录：{len(skipped_rows)}；"
            f"详见 {OUTPUT_DIR / 'skipped_records.csv'}"
        )

    columns = [
        "run",
        "window",
        "metric",
        "baseline",
        "n_issues",
        "repeats_per_issue",
        "model_mean",
        "baseline_mean",
        "mean_difference",
        "ci_lower",
        "ci_upper",
        "p_value",
        "p_holm_within_run_baseline",
        "mean_within_issue_repeat_sd",
        "significant_holm_0_05",
    ]

    print()
    print(summary[columns].round(6).to_string(index=False))

    print()
    print("统计解释：")
    print("1. mean_difference = 模型指标 - 随机基线指标；正数表示模型实测更高。")
    print("2. 每一期的随机结果先对 100 次重复取平均，再进行配对统计。")
    print("3. 置信区间和配对检验以开奖期号为单位，不把重复抽样伪装成独立开奖。")
    print("4. mean_within_issue_repeat_sd 越大，说明随机组合结果受抽样影响越大。")
    print("5. 随机种子不包含 window；同一期、相同注数和 repeat 会复用同一随机对照。")
    print("6. 多样性随机组沿用前区交集上限 2、3、4、5 的逐级放宽规则。")
    print("7. 本实验衡量历史回测差异，不保证未来中奖概率或收益。")


if __name__ == "__main__":
    main()
