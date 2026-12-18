from __future__ import annotations

import argparse
import json
import random
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.v5_backtest_learning import (
    build_actual_numbers,
    build_history,
    load_history,
    validate_row,
)
from recommend.dlt_recommendation_pipeline import (
    DLTRecommendationPipeline,
    PipelineRequest,
)


TABLE = "fusion_recommendation_backtest"
FORMAL_DB = (ROOT / "database" / "learning.db").resolve()


def normalize_number_list(value):
    """Normalize a list of lottery numbers without guessing missing values."""
    if not isinstance(value, (list, tuple, set)):
        return None

    try:
        return [int(item) for item in value]
    except (TypeError, ValueError):
        return None


def evaluate_recommendations(
    recommendations,
    actual_front,
    actual_back,
):
    """Evaluate final single tickets, not independent model number lists."""

    actual_front = normalize_number_list(actual_front)
    actual_back = normalize_number_list(actual_back)

    if (
        actual_front is None
        or actual_back is None
        or len(actual_front) != 5
        or len(actual_back) != 2
    ):
        raise ValueError("Actual draw must contain 5 front and 2 back numbers.")

    if (
        len(set(actual_front)) != 5
        or len(set(actual_back)) != 2
        or not all(1 <= n <= 35 for n in actual_front)
        or not all(1 <= n <= 12 for n in actual_back)
    ):
        raise ValueError("Actual draw contains invalid or duplicate numbers.")

    recommendations = list(recommendations or [])
    details = []

    for rank, raw in enumerate(recommendations, start=1):
        if not isinstance(raw, dict):
            details.append({
                "rank": rank,
                "valid": False,
                "reason": "recommendation is not a dictionary",
            })
            continue

        item = dict(raw)
        candidate = item.get("candidate")

        if isinstance(candidate, dict):
            merged = dict(candidate)
            merged.update(item)
            item = merged

        front = normalize_number_list(
            item.get("front", item.get("front_numbers"))
        )
        back = normalize_number_list(
            item.get("back", item.get("back_numbers"))
        )

        valid = (
            front is not None
            and back is not None
            and len(front) == 5
            and len(back) == 2
            and len(set(front)) == 5
            and len(set(back)) == 2
            and all(1 <= n <= 35 for n in front)
            and all(1 <= n <= 12 for n in back)
        )

        if not valid:
            details.append({
                "rank": rank,
                "valid": False,
                "reason": "invalid single-ticket front/back structure",
            })
            continue

        front_hits = sorted(set(front) & set(actual_front))
        back_hits = sorted(set(back) & set(actual_back))

        score = None
        for key in ("final_score", "score", "total_score", "strategy_score"):
            try:
                if item.get(key) is not None:
                    score = float(item[key])
                    break
            except (TypeError, ValueError):
                continue

        details.append({
            "rank": rank,
            "valid": True,
            "front": sorted(front),
            "back": sorted(back),
            "front_hit_numbers": front_hits,
            "back_hit_numbers": back_hits,
            "front_hit_count": len(front_hits),
            "back_hit_count": len(back_hits),
            "exact_ticket_match": (
                set(front) == set(actual_front)
                and set(back) == set(actual_back)
            ),
            "score": score,
        })

    valid_details = [
        item for item in details if item.get("valid")
    ]

    front_counts = [
        item["front_hit_count"] for item in valid_details
    ]
    back_counts = [
        item["back_hit_count"] for item in valid_details
    ]

    return {
        "recommendation_count": len(recommendations),
        "valid_ticket_count": len(valid_details),
        "invalid_ticket_count": len(details) - len(valid_details),
        "total_front_hits": sum(front_counts),
        "average_front_hits": round(mean(front_counts), 6) if front_counts else 0.0,
        "max_front_hits": max(front_counts, default=0),
        "total_back_hits": sum(back_counts),
        "average_back_hits": round(mean(back_counts), 6) if back_counts else 0.0,
        "max_back_hits": max(back_counts, default=0),
        "exact_ticket_count": sum(
            bool(item["exact_ticket_match"]) for item in valid_details
        ),
        "ticket_results": details,
    }


def ensure_isolated_database(db_path):
    """Protect the formal learning database and refuse populated test databases."""

    resolved = db_path.resolve()

    if resolved == FORMAL_DB:
        raise ValueError(
            "Refusing to use the formal learning database; choose a separate test DB."
        )

    if not db_path.exists() or db_path.stat().st_size == 0:
        return

    try:
        with sqlite3.connect(str(resolved)) as conn:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }

            protected_tables = (
                "learning_records",
                "model_performance",
                TABLE,
            )

            for name in protected_tables:
                if name in tables:
                    count = conn.execute(
                        f'SELECT COUNT(*) FROM "{name}"'
                    ).fetchone()[0]

                    if count:
                        raise ValueError(
                            f"Database already contains {count} rows in {name}; "
                            "use a fresh isolated database."
                        )
    except sqlite3.DatabaseError as exc:
        raise ValueError(
            f"Cannot safely inspect existing database: {resolved}"
        ) from exc


def create_results_table(db_path):
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS {TABLE} (
                issue TEXT PRIMARY KEY,
                draw_date TEXT NOT NULL,
                training_history_count INTEGER NOT NULL,
                candidate_count INTEGER NOT NULL,
                top_n INTEGER NOT NULL,
                append INTEGER NOT NULL,
                pipeline_success INTEGER NOT NULL,
                pipeline_errors_json TEXT NOT NULL,
                predictor_model_count INTEGER NOT NULL,
                registry_model_count INTEGER NOT NULL,
                weights_json TEXT NOT NULL,
                actual_front_json TEXT NOT NULL,
                actual_back_json TEXT NOT NULL,
                recommendation_count INTEGER NOT NULL,
                valid_ticket_count INTEGER NOT NULL,
                invalid_ticket_count INTEGER NOT NULL,
                total_front_hits INTEGER NOT NULL,
                average_front_hits REAL NOT NULL,
                max_front_hits INTEGER NOT NULL,
                total_back_hits INTEGER NOT NULL,
                average_back_hits REAL NOT NULL,
                max_back_hits INTEGER NOT NULL,
                exact_ticket_count INTEGER NOT NULL,
                recommendations_json TEXT NOT NULL,
                ticket_results_json TEXT NOT NULL,
                learning_error TEXT,
                created_at TEXT NOT NULL
            )
        """)
        conn.commit()


def save_result(db_path, row):
    columns = list(row.keys())
    placeholders = ", ".join("?" for _ in columns)
    column_sql = ", ".join(f'"{name}"' for name in columns)

    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            f'INSERT INTO {TABLE} ({column_sql}) VALUES ({placeholders})',
            [row[name] for name in columns],
        )
        conn.commit()


def run_backtest(
    start_train=200,
    target_count=1,
    top_n=10,
    candidate_count=10000,
    db_path=None,
    append=False,
    seed=20261024,
):
    if start_train < 1:
        raise ValueError("start_train must be positive.")
    if target_count < 1:
        raise ValueError("target_count must be positive.")
    if top_n < 1:
        raise ValueError("top_n must be positive.")
    if candidate_count < 1:
        raise ValueError("candidate_count must be positive.")

    if db_path is None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        db_path = ROOT / "database" / f"fusion_backtest_{stamp}.db"
    else:
        db_path = Path(db_path)
        if not db_path.is_absolute():
            db_path = ROOT / db_path

    db_path = db_path.resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    ensure_isolated_database(db_path)

    df = load_history()
    if len(df) <= start_train:
        raise ValueError("Not enough historical records for the requested training window.")

    actual_target_count = min(target_count, len(df) - start_train)
    first_position = len(df) - actual_target_count

    print("=" * 72)
    print("DLT-LAB FUSION RECOMMENDATION ROLLING BACKTEST")
    print("=" * 72)
    print(f"History rows: {len(df)}")
    print(f"Target count: {actual_target_count}")
    print(f"TOP N tickets: {top_n}")
    print(f"Candidate count: {candidate_count}")
    print(f"Random seed: {seed}")
    print(f"Isolated DB: {db_path}")

    pipeline = DLTRecommendationPipeline(db_path=str(db_path))
    predictor_models = getattr(
        getattr(pipeline, "predictor", None),
        "models",
        {},
    )
    print(f"Predictor model count: {len(predictor_models)}")

    create_results_table(db_path)

    succeeded = 0
    failed = 0
    learned = 0

    for step, position in enumerate(
        range(first_position, len(df)),
        start=1,
    ):
        target_row = df.iloc[position]

        issue = str(target_row["issue"])
        draw_date = target_row["draw_date"].strftime("%Y-%m-%d")

        print()
        print("-" * 72)
        print(f"[{step}/{actual_target_count}] issue={issue}, date={draw_date}")

        if not validate_row(target_row):
            print("Invalid history row; skipping.")
            failed += 1
            continue

        train_df = df.iloc[:position].copy()
        train_history = build_history(train_df)

        actual_front = build_actual_numbers(target_row)
        actual_back = [
            int(target_row["back1"]),
            int(target_row["back2"]),
        ]

        print(f"Training history count: {len(train_history)}")

        request = PipelineRequest(
            budget=None,
            append=append,
            mode="single",
            top_n=top_n,
            history=train_history,
        )

        # Seed only inside this backtest process. The production model is unchanged.
        random.seed(seed + position)

        try:
            result = pipeline.run(
                request,
                history=train_history,
                candidate_count=candidate_count,
            )
        except Exception as exc:
            print(f"Pipeline raised an exception: {exc}")
            failed += 1
            continue

        pipeline_success = bool(getattr(result, "success", False))
        errors = list(getattr(result, "errors", []) or [])
        recommendations = list(
            getattr(result, "recommendations", []) or []
        )

        predictions = getattr(pipeline, "last_predictions", {}) or {}
        context = getattr(pipeline, "last_context", {}) or {}
        weights = context.get("weights", {})
        if not isinstance(weights, dict):
            weights = {}

        evaluation = evaluate_recommendations(
            recommendations,
            actual_front,
            actual_back,
        )

        print(f"Pipeline success: {pipeline_success}")
        print(f"Final recommendations: {evaluation['recommendation_count']}")
        print(f"Valid single tickets: {evaluation['valid_ticket_count']}")
        print(f"Invalid ticket structures: {evaluation['invalid_ticket_count']}")
        print(f"Total front hits across tickets: {evaluation['total_front_hits']}")
        print(f"Average front hits per valid ticket: {evaluation['average_front_hits']:.4f}")
        print(f"Total back hits across tickets: {evaluation['total_back_hits']}")
        print(f"Average back hits per valid ticket: {evaluation['average_back_hits']:.4f}")
        print(f"Exact 5+2 ticket matches: {evaluation['exact_ticket_count']}")
        print(f"Effective weight model count: {len(weights)}")
        print(f"Weight sum: {sum(float(v) for v in weights.values()):.8f}")

        for ticket in evaluation["ticket_results"]:
            if not ticket.get("valid"):
                print(f"  ticket #{ticket['rank']}: INVALID")
                continue

            print(
                f"  ticket #{ticket['rank']:02d}: "
                f"front_hits={ticket['front_hit_count']}, "
                f"back_hits={ticket['back_hit_count']}, "
                f"front={ticket['front']}, "
                f"back={ticket['back']}"
            )

        learning_error = None

        # The current draw is evaluated only after pipeline.run() has returned.
        # Learning is saved afterward, so it cannot affect this issue's prediction.
        if pipeline_success and isinstance(predictions, dict) and predictions:
            try:
                pipeline.learn(
                    predictions=predictions,
                    actual_numbers=actual_front,
                    issue=issue,
                    draw_date=draw_date,
                    top_n=top_n,
                )
                learned += 1
            except Exception as exc:
                learning_error = str(exc)
                print(f"Learning failed for {issue}: {learning_error}")

        recommendations_json = json.dumps(
            recommendations,
            ensure_ascii=True,
            default=str,
        )
        ticket_results_json = json.dumps(
            evaluation["ticket_results"],
            ensure_ascii=True,
            default=str,
        )

        row = {
            "issue": issue,
            "draw_date": draw_date,
            "training_history_count": len(train_history),
            "candidate_count": candidate_count,
            "top_n": top_n,
            "append": int(append),
            "pipeline_success": int(pipeline_success),
            "pipeline_errors_json": json.dumps(
                errors,
                ensure_ascii=True,
                default=str,
            ),
            "predictor_model_count": len(predictor_models),
            "registry_model_count": len(getattr(pipeline, "models", {}) or {}),
            "weights_json": json.dumps(
                weights,
                ensure_ascii=True,
                default=str,
            ),
            "actual_front_json": json.dumps(actual_front),
            "actual_back_json": json.dumps(actual_back),
            "recommendation_count": evaluation["recommendation_count"],
            "valid_ticket_count": evaluation["valid_ticket_count"],
            "invalid_ticket_count": evaluation["invalid_ticket_count"],
            "total_front_hits": evaluation["total_front_hits"],
            "average_front_hits": evaluation["average_front_hits"],
            "max_front_hits": evaluation["max_front_hits"],
            "total_back_hits": evaluation["total_back_hits"],
            "average_back_hits": evaluation["average_back_hits"],
            "max_back_hits": evaluation["max_back_hits"],
            "exact_ticket_count": evaluation["exact_ticket_count"],
            "recommendations_json": recommendations_json,
            "ticket_results_json": ticket_results_json,
            "learning_error": learning_error,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }

        save_result(db_path, row)

        if pipeline_success:
            succeeded += 1
        else:
            failed += 1

    with sqlite3.connect(str(db_path)) as conn:
        records = conn.execute(
            f"""
            SELECT
                COUNT(*),
                SUM(valid_ticket_count),
                SUM(total_front_hits),
                SUM(total_back_hits),
                SUM(exact_ticket_count)
            FROM {TABLE}
            """
        ).fetchone()

    issue_count, valid_tickets, front_hits, back_hits, exact_tickets = (
        int(value or 0) for value in records
    )

    print()
    print("=" * 72)
    print("FUSION BACKTEST SUMMARY")
    print("=" * 72)
    print(f"Issues recorded: {issue_count}")
    print(f"Pipeline successes: {succeeded}")
    print(f"Pipeline failures or invalid rows: {failed}")
    print(f"Issues with learning saved: {learned}")
    print(f"Valid final tickets: {valid_tickets}")
    print(
        "Overall front hits per valid ticket: "
        f"{front_hits / valid_tickets:.4f}"
        if valid_tickets else "Overall front hits per valid ticket: 0"
    )
    print(
        "Overall back hits per valid ticket: "
        f"{back_hits / valid_tickets:.4f}"
        if valid_tickets else "Overall back hits per valid ticket: 0"
    )
    print(f"Exact 5+2 ticket matches: {exact_tickets}")
    print(f"Results database: {db_path}")

    return {
        "db_path": str(db_path),
        "issues_recorded": issue_count,
        "pipeline_successes": succeeded,
        "pipeline_failures": failed,
        "learning_saved": learned,
        "valid_tickets": valid_tickets,
        "total_front_hits": front_hits,
        "total_back_hits": back_hits,
        "exact_ticket_matches": exact_tickets,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Rolling backtest through the production single-mode recommendation pipeline."
    )
    parser.add_argument("--start-train", type=int, default=200)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--top-n", type=int, default=10)
    parser.add_argument("--candidate-count", type=int, default=10000)
    parser.add_argument("--db-path", default=None)
    parser.add_argument("--append", action="store_true")
    parser.add_argument("--seed", type=int, default=20261024)
    args = parser.parse_args()

    run_backtest(
        start_train=args.start_train,
        target_count=args.count,
        top_n=args.top_n,
        candidate_count=args.candidate_count,
        db_path=args.db_path,
        append=args.append,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()