# -*- coding: utf-8 -*-
"""Compare fixed walk-forward history windows for DLT-LAB."""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from learning.learning_engine import LearningEngine
from learning.learning_repository import LearningRepository
from recommend.dlt_recommendation_pipeline import (
    DLTRecommendationPipeline,
)

DATA_PATH = PROJECT_ROOT / "data" / "dlt_history_full.csv"
OUTPUT_ROOT = PROJECT_ROOT / "data" / "backtest_window_comparison"

DEFAULT_WINDOWS = (500, 1000, 1500, 2000)

COLUMNS = [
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

FRONT_COLUMNS = [
    "front1",
    "front2",
    "front3",
    "front4",
    "front5",
]

BACK_COLUMNS = ["back1", "back2"]

METRIC_KEYS = [
    "mean_front_hits_per_ticket",
    "mean_back_hits_per_ticket",
    "mean_total_hits_per_ticket",
    "best_front_hits",
    "best_back_hits",
    "best_total_hits",
    "tickets_front_3plus",
    "tickets_front_4plus",
    "tickets_back_1plus",
    "tickets_back_2plus",
    "draw_any_front_3plus",
    "draw_any_front_4plus",
    "draw_any_back_1plus",
    "draw_any_back_2plus",
]


def load_full_history(path: Path) -> pd.DataFrame:
    """Load and strictly validate the official full-history CSV."""
    if not path.is_file():
        raise FileNotFoundError(
            f"Full history file not found: {path}"
        )

    df = pd.read_csv(
        path,
        dtype={"issue": "string"},
    )

    missing = [
        column for column in COLUMNS
        if column not in df.columns
    ]
    if missing:
        raise ValueError(
            f"History file is missing columns: {missing}"
        )

    df = df[COLUMNS].copy()
    df["issue"] = df["issue"].str.strip()

    if df["issue"].isna().any() or df["issue"].eq("").any():
        raise ValueError("History contains blank issue numbers.")

    if not df["issue"].str.fullmatch(r"\d+").all():
        raise ValueError("History contains non-numeric issue numbers.")

    if df["issue"].duplicated().any():
        duplicates = df.loc[
            df["issue"].duplicated(keep=False), "issue"
        ].tolist()
        raise ValueError(
            f"Duplicate issue numbers found: {duplicates[:10]}"
        )

    df["draw_date"] = pd.to_datetime(
        df["draw_date"],
        errors="coerce",
    )

    if df["draw_date"].isna().any():
        raise ValueError("History contains invalid draw dates.")

    for column in FRONT_COLUMNS + BACK_COLUMNS:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    if df[FRONT_COLUMNS + BACK_COLUMNS].isna().any().any():
        raise ValueError("History contains missing or invalid numbers.")

    for column in FRONT_COLUMNS + BACK_COLUMNS:
        values = df[column]
        if not (values % 1 == 0).all():
            raise ValueError(
                f"History column {column} contains non-integer values."
            )
        df[column] = values.astype(int)

    df["_issue_number"] = df["issue"].astype("int64")
    df = df.sort_values(
        "_issue_number",
        ascending=True,
    ).reset_index(drop=True)

    for _, row in df.iterrows():
        front = [int(row[c]) for c in FRONT_COLUMNS]
        back = [int(row[c]) for c in BACK_COLUMNS]
        issue = row["issue"]

        if len(set(front)) != 5 or any(
            value < 1 or value > 35 for value in front
        ):
            raise ValueError(
                f"Invalid front numbers at issue {issue}: {front}"
            )

        if len(set(back)) != 2 or any(
            value < 1 or value > 12 for value in back
        ):
            raise ValueError(
                f"Invalid back numbers at issue {issue}: {back}"
            )

    dates = df["draw_date"]
    if not dates.is_monotonic_increasing:
        raise ValueError(
            "Draw dates are not chronological when sorted by issue."
        )

    return df.drop(columns=["_issue_number"])


def build_history(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Build the history format used by the existing recommendation pipeline."""
    history = []

    for _, row in df.iterrows():
        front = [int(row[c]) for c in FRONT_COLUMNS]
        back = [int(row[c]) for c in BACK_COLUMNS]

        history.append(
            {
                "issue": str(row["issue"]),
                "draw_date": row["draw_date"].strftime("%Y-%m-%d"),
                "front": front,
                "back": back,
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


def extract_zone_numbers(
    source: Any,
    keys: tuple[str, ...],
    lower: int,
    upper: int,
    expected_count: int,
) -> list[int] | None:
    if not isinstance(source, dict):
        return None

    value = None
    for key in keys:
        if key in source:
            value = source[key]
            break

    if not isinstance(value, (list, tuple)):
        return None

    try:
        numbers = [int(item) for item in value]
    except (TypeError, ValueError):
        return None

    if len(numbers) != expected_count:
        return None

    if len(set(numbers)) != expected_count:
        return None

    if any(number < lower or number > upper for number in numbers):
        return None

    return sorted(numbers)


def extract_ticket(item: Any) -> tuple[list[int], list[int]] | None:
    """Extract and validate a ticket from supported result shapes."""
    if not isinstance(item, dict):
        return None

    sources = [item]

    for key in ("ticket", "candidate", "recommendation", "result"):
        nested = item.get(key)
        if isinstance(nested, dict):
            sources.append(nested)

    for source in sources:
        front = extract_zone_numbers(
            source,
            ("front", "front_numbers", "red"),
            1,
            35,
            5,
        )
        back = extract_zone_numbers(
            source,
            ("back", "back_numbers", "blue"),
            1,
            12,
            2,
        )

        if front is not None and back is not None:
            return front, back

    return None


def extract_tickets(result: Any, top_n: int) -> list[tuple[list[int], list[int]]]:
    if isinstance(result, dict):
        success = result.get("success", True)
        recommendations = result.get("recommendations", [])
        errors = result.get("errors", [])
    else:
        success = getattr(result, "success", False)
        recommendations = getattr(result, "recommendations", [])
        errors = getattr(result, "errors", [])

    if not success:
        raise RuntimeError(
            f"Recommendation pipeline failed: {errors}"
        )

    if not isinstance(recommendations, list):
        raise RuntimeError("Recommendation result is not a list.")

    tickets = []
    seen = set()

    for item in recommendations:
        ticket = extract_ticket(item)
        if ticket is None:
            continue

        identity = (tuple(ticket[0]), tuple(ticket[1]))
        if identity in seen:
            continue

        seen.add(identity)
        tickets.append(ticket)

        if len(tickets) >= top_n:
            break

    if not tickets:
        raise RuntimeError(
            "No valid front/back tickets could be extracted "
            "from the recommendation result."
        )

    return tickets


def make_random_tickets(
    issue: str,
    count: int,
    seed: int,
) -> list[tuple[list[int], list[int]]]:
    """Generate one reproducible baseline shared by all windows per issue."""
    rng = random.Random(seed + int(issue))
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


def evaluate_tickets(
    tickets: list[tuple[list[int], list[int]]],
    actual_front: list[int],
    actual_back: list[int],
) -> dict[str, float | int]:
    if not tickets:
        raise ValueError("Cannot evaluate an empty ticket list.")

    front_hits = [
        len(set(front) & set(actual_front))
        for front, _ in tickets
    ]
    back_hits = [
        len(set(back) & set(actual_back))
        for _, back in tickets
    ]
    total_hits = [
        front + back
        for front, back in zip(front_hits, back_hits)
    ]

    return {
        "mean_front_hits_per_ticket": round(mean(front_hits), 6),
        "mean_back_hits_per_ticket": round(mean(back_hits), 6),
        "mean_total_hits_per_ticket": round(mean(total_hits), 6),
        "best_front_hits": max(front_hits),
        "best_back_hits": max(back_hits),
        "best_total_hits": max(total_hits),
        "tickets_front_3plus": sum(value >= 3 for value in front_hits),
        "tickets_front_4plus": sum(value >= 4 for value in front_hits),
        "tickets_back_1plus": sum(value >= 1 for value in back_hits),
        "tickets_back_2plus": sum(value >= 2 for value in back_hits),
        "draw_any_front_3plus": int(max(front_hits) >= 3),
        "draw_any_front_4plus": int(max(front_hits) >= 4),
        "draw_any_back_1plus": int(max(back_hits) >= 1),
        "draw_any_back_2plus": int(max(back_hits) >= 2),
    }


def create_run_directory() -> Path:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    base = datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
    candidate = OUTPUT_ROOT / base
    candidate.mkdir(parents=False, exist_ok=False)

    return candidate


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"Refusing to write an empty CSV: {path}")

    pd.DataFrame(rows).to_csv(
        path,
        index=False,
        encoding="utf-8-sig",
    )


def build_summary(
    window: int,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    valid = [
        row for row in rows
        if row.get("status") == "success"
    ]

    summary: dict[str, Any] = {
        "window": window,
        "requested_target_periods": len(rows),
        "successful_target_periods": len(valid),
        "failed_target_periods": len(rows) - len(valid),
        "success_rate": round(len(valid) / len(rows), 6) if rows else 0.0,
        "mean_model_ticket_count": round(
            mean([row["model_ticket_count"] for row in valid]), 4
        ) if valid else 0.0,
    }

    for prefix in ("model", "random"):
        for metric in METRIC_KEYS:
            column = f"{prefix}_{metric}"
            values = [
                float(row[column])
                for row in valid
                if row.get(column) is not None
            ]

            summary[column] = (
                round(mean(values), 6)
                if values
                else None
            )

    compare_metrics = [
        "mean_front_hits_per_ticket",
        "mean_back_hits_per_ticket",
        "mean_total_hits_per_ticket",
        "draw_any_front_3plus",
        "draw_any_front_4plus",
        "draw_any_back_1plus",
        "draw_any_back_2plus",
    ]

    for metric in compare_metrics:
        model_value = summary.get(f"model_{metric}")
        random_value = summary.get(f"random_{metric}")

        summary[f"delta_{metric}_model_minus_random"] = (
            round(model_value - random_value, 6)
            if model_value is not None and random_value is not None
            else None
        )

    return summary


def run_comparison(args: argparse.Namespace) -> Path:
    history = load_full_history(Path(args.data).resolve())

    windows = sorted(set(args.windows))
    if not windows or any(window <= 0 for window in windows):
        raise ValueError("All window sizes must be positive integers.")

    if args.top_n <= 0:
        raise ValueError("--top-n must be positive.")

    if args.candidate_count <= 0:
        raise ValueError("--candidate-count must be positive.")

    largest_window = max(windows)

    if args.offset < 0:
        raise ValueError("--offset cannot be negative.")

    # Offset excludes this many latest draws from the target interval.
    # Those later draws remain available in the full CSV, but will not
    # become target issues in this experiment.
    target_end = len(history) - args.offset
    available_targets = target_end - largest_window

    if available_targets <= 0:
        raise ValueError(
            f"History has {len(history)} draws, offset is {args.offset}, "
            f"and window is {largest_window}; no eligible targets remain."
        )

    if args.count == 0:
        target_count = available_targets
    elif args.count < 0:
        raise ValueError("--count cannot be negative.")
    else:
        target_count = args.count

    if target_count > available_targets:
        raise ValueError(
            f"Requested {target_count} target periods, but only "
            f"{available_targets} are available for this offset and "
            f"the {largest_window}-draw window."
        )

    # All windows use the same contiguous target interval.
    target_start = target_end - target_count
    if target_start < largest_window:
        raise ValueError(
            "The target interval starts before the largest training "
            "window can be formed."
        )

    target_positions = list(range(target_start, target_end))

    run_dir = create_run_directory()

    metadata = {
        "source_file": str(Path(args.data).resolve()),
        "history_periods": len(history),
        "oldest_issue": str(history.iloc[0]["issue"]),
        "latest_issue": str(history.iloc[-1]["issue"]),
        "windows": windows,
        "target_count": target_count,
        "target_offset_from_latest": args.offset,
        "target_start_issue": str(history.iloc[target_positions[0]]["issue"]),
        "target_end_issue": str(history.iloc[target_positions[-1]]["issue"]),
        "top_n": args.top_n,
        "candidate_count": args.candidate_count,
        "random_seed": args.seed,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "note": (
            "Each prediction uses only draws strictly before its target. "
            "Each window has an independent LearningRepository and LearningEngine. "
            "The random baseline is reproducible per target issue and shared "
            "across windows."
        ),
    }

    (run_dir / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("=" * 72)
    print("DLT-LAB FIXED-WINDOW WALK-FORWARD COMPARISON")
    print("=" * 72)
    print(f"Full history: {len(history)} draws")
    print(f"Window sizes: {windows}")
    print(f"Common target periods: {target_count}")
    print(
        f"Target issues: {metadata['target_start_issue']} "
        f"to {metadata['target_end_issue']}"
    )
    print(f"Output directory: {run_dir}")

    all_period_rows: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []

    for window in windows:
        print()
        print("-" * 72)
        print(f"STARTING WINDOW: {window}")
        print("-" * 72)

        window_dir = run_dir / f"window_{window}"
        window_dir.mkdir(parents=True, exist_ok=False)
        experiment_db = window_dir / "learning.db"

        # Explicitly inject the same repository into Pipeline and LearningEngine.
        repository = LearningRepository(db_path=str(experiment_db))
        learning_engine = LearningEngine(repository=repository)

        pipeline = DLTRecommendationPipeline(
            db_path=str(experiment_db),
            repository=repository,
            learning_engine=learning_engine,
        )

        period_rows: list[dict[str, Any]] = []

        for ordinal, position in enumerate(target_positions, start=1):
            target = history.iloc[position]
            issue = str(target["issue"])
            draw_date = target["draw_date"].strftime("%Y-%m-%d")

            # Fixed rolling window: only the immediately preceding draws.
            train_df = history.iloc[position - window:position].copy()

            if len(train_df) != window:
                raise RuntimeError(
                    f"Window invariant failed for {issue}: "
                    f"expected {window}, got {len(train_df)}"
                )

            train_history = build_history(train_df)
            actual_front = [
                int(target[column]) for column in FRONT_COLUMNS
            ]
            actual_back = [
                int(target[column]) for column in BACK_COLUMNS
            ]

            record: dict[str, Any] = {
                "window": window,
                "issue": issue,
                "draw_date": draw_date,
                "training_count": len(train_history),
                "status": "failed",
                "model_ticket_count": 0,
                "random_ticket_count": 0,
                "learning_saved": False,
                "learning_error": "",
                "error": "",
                "model_tickets_json": "[]",
            }

            print(
                f"[window={window}] [{ordinal}/{target_count}] "
                f"issue={issue}, train={len(train_history)}"
            )

            try:
                result = pipeline.run(
                    history=train_history,
                    budget=float(args.top_n * 2),
                    append=False,
                    mode="single",
                    top_n=args.top_n,
                    candidate_count=args.candidate_count,
                )

                tickets = extract_tickets(result, args.top_n)

                # Same reproducible random-ticket pool for this target
                # across all window groups.
                random_pool = make_random_tickets(
                    issue=issue,
                    count=args.top_n,
                    seed=args.seed,
                )
                random_tickets = random_pool[:len(tickets)]

                model_metrics = evaluate_tickets(
                    tickets,
                    actual_front,
                    actual_back,
                )
                random_metrics = evaluate_tickets(
                    random_tickets,
                    actual_front,
                    actual_back,
                )

                record["status"] = "success"
                record["model_ticket_count"] = len(tickets)
                record["random_ticket_count"] = len(random_tickets)
                record["model_tickets_json"] = json.dumps(
                    [
                        {"front": front, "back": back}
                        for front, back in tickets
                    ],
                    ensure_ascii=False,
                )

                for key, value in model_metrics.items():
                    record[f"model_{key}"] = value

                for key, value in random_metrics.items():
                    record[f"random_{key}"] = value

                # Update the experiment's learning repository only after the
                # prediction and its evaluation have been made.
                predictions = getattr(pipeline, "last_predictions", None)

                if isinstance(predictions, dict) and predictions:
                    try:
                        pipeline.learn(
                            predictions=predictions,
                            actual_numbers=actual_front,
                            issue=issue,
                            draw_date=draw_date,
                            top_n=args.top_n,
                        )
                        record["learning_saved"] = True
                    except Exception as exc:
                        record["learning_error"] = str(exc)
                        print(f"  Learning warning: {exc}")
                else:
                    record["learning_error"] = (
                        "No model predictions were available for learning."
                    )

                print(
                    "  Model mean front/back hits per ticket: "
                    f"{model_metrics['mean_front_hits_per_ticket']:.4f} / "
                    f"{model_metrics['mean_back_hits_per_ticket']:.4f}"
                )
                print(
                    "  Random mean front/back hits per ticket: "
                    f"{random_metrics['mean_front_hits_per_ticket']:.4f} / "
                    f"{random_metrics['mean_back_hits_per_ticket']:.4f}"
                )

            except Exception as exc:
                record["error"] = str(exc)
                print(f"  FAILED: {exc}")

            period_rows.append(record)
            all_period_rows.append(record)

        write_csv(window_dir / "period_results.csv", period_rows)
        summary = build_summary(window, period_rows)
        summary_rows.append(summary)

        print()
        print(
            f"Window {window}: "
            f"{summary['successful_target_periods']}/{target_count} "
            "target predictions succeeded."
        )

    write_csv(run_dir / "period_results.csv", all_period_rows)
    write_csv(run_dir / "summary.csv", summary_rows)

    print()
    print("=" * 72)
    print("COMPARISON COMPLETE")
    print("=" * 72)

    summary_df = pd.DataFrame(summary_rows)
    display_columns = [
        "window",
        "requested_target_periods",
        "successful_target_periods",
        "failed_target_periods",
        "model_mean_front_hits_per_ticket",
        "random_mean_front_hits_per_ticket",
        "model_mean_back_hits_per_ticket",
        "random_mean_back_hits_per_ticket",
        "model_draw_any_front_3plus",
        "random_draw_any_front_3plus",
        "model_draw_any_back_1plus",
        "random_draw_any_back_1plus",
    ]

    print(summary_df[display_columns].to_string(index=False))
    print()
    print(f"Summary CSV: {run_dir / 'summary.csv'}")
    print(f"Period CSV:  {run_dir / 'period_results.csv'}")
    print(f"Metadata:    {run_dir / 'metadata.json'}")
    print(f"Independent databases: {run_dir / 'window_*' / 'learning.db'}")

    return run_dir


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Compare 500/1000/1500/2000-draw fixed rolling windows "
            "using the full DLT-LAB history."
        )
    )

    parser.add_argument(
        "--data",
        default=str(DATA_PATH),
        help="Full history CSV path.",
    )
    parser.add_argument(
        "--windows",
        default="500,1000,1500,2000",
        help="Comma-separated fixed history windows.",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=100,
        help="Number of common recent target draws. Use 0 for all eligible targets.",
    )
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        help="Exclude this many latest draws from the target interval.",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=10,
        help="Number of recommended tickets per target.",
    )
    parser.add_argument(
        "--candidate-count",
        type=int,
        default=10000,
        help="Candidate generation count for the production pipeline.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=20261021,
        help="Seed for the reproducible random baseline.",
    )

    args = parser.parse_args()

    try:
        args.windows = [
            int(part.strip())
            for part in args.windows.split(",")
            if part.strip()
        ]
    except ValueError as exc:
        parser.error(f"Invalid --windows value: {exc}")

    return args


def main() -> None:
    args = parse_args()

    try:
        run_comparison(args)
    except KeyboardInterrupt:
        print("\nComparison interrupted by user.")
        raise SystemExit(130)
    except Exception as exc:
        print(f"\nComparison failed: {exc}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
