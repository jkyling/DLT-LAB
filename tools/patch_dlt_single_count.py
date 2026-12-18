from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys


ENGINE_PATH = Path("recommend/recommendation_engine.py")
PIPELINE_PATH = Path("recommend/dlt_recommendation_pipeline.py")
APP_PATH = Path("app/recommendation_app.py")


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(
            f"补丁中止：{label} 预期匹配 1 次，实际匹配 {count} 次。"
            "没有写入任何文件。请检查当前代码版本。"
        )
    return text.replace(old, new, 1)


def main() -> int:
    root = Path.cwd()
    paths = [root / ENGINE_PATH, root / PIPELINE_PATH, root / APP_PATH]
    missing = [str(p.relative_to(root)) for p in paths if not p.is_file()]
    if missing:
        print("错误：请先切换到 DLT-LAB 项目根目录。找不到：")
        print("\n".join(missing))
        return 2

    engine_path, pipeline_path, app_path = paths
    engine = engine_path.read_text(encoding="utf-8")
    pipeline = pipeline_path.read_text(encoding="utf-8")
    app = app_path.read_text(encoding="utf-8")

    # 1) RecommendationEngine：单式绕过预算方案枚举，按 top_n 选择候选。
    engine_anchor = (
        "        # --------------------------------------------------------\n"
        "        # 3. 生成预算投注结构\n"
        "        # --------------------------------------------------------\n"
    )
    engine_insert = '''        # --------------------------------------------------------
        # 单式：按用户指定注数选择，不通过预算枚举投注方案。
        # 预算只记录最终方案金额，不参与候选筛选。
        # 胆拖/混合仍保留原有独立路径。
        # --------------------------------------------------------
        if mode == "single":
            requested_count = int(top_n)
            unit_price = 3.0 if bool(append) else 2.0
            total_cost = requested_count * unit_price

            plan = {
                "mode": "single",
                "combination_count": requested_count,
                "single_count": requested_count,
                "total_cost": total_cost,
                "append": bool(append),
                "unit_price": unit_price,
                "metadata": {
                    "type": "single",
                    "single_count": requested_count,
                    "selection_basis": "requested_count",
                    "budget_independent": True,
                },
            }

            # 保留评分方法作为候选选择依据，但不调用预算优化器。
            if isinstance(getattr(self, "_score_context", None), dict):
                self._score_context["budget"] = total_cost
                self._score_context["append"] = bool(append)
                self._score_context["mode"] = "single"
                self._score_context["top_n"] = requested_count

            selected = self._score_and_select(
                candidate_pool,
                requested_count,
                history,
            )

            recommendations = [
                self._make_single_result(candidate, plan)
                for candidate in (selected or [])
            ]
            recommendations.sort(
                key=lambda item: float(item.get("score", 0.0)),
                reverse=True,
            )
            recommendations = recommendations[:requested_count]

            return {
                "version": self.VERSION,
                "budget": total_cost,
                "append": bool(append),
                "mode": "single",
                "candidate_count": len(candidate_pool),
                "budget_plan_count": 1,
                "recommendation_count": len(recommendations),
                "recommendations": recommendations,
                # 保留旧字段，兼容现有调用方；该方案由注数直接计算。
                "budget_plans": [plan],
            }

'''
    engine = replace_once(engine, engine_anchor, engine_insert + engine_anchor,
                          "RecommendationEngine 单式分支插入点")

    # 2) Pipeline：single 模式不通过 BudgetOptimizer 过滤候选。
    old_optimizer_block = '''        else:
            mode_candidates = self._run_budget_optimizer(
                candidates,
                request,
            )

            recommendations = self._run_recommendation_engine(
'''
    new_optimizer_block = '''        else:
            if str(request.mode).strip().lower() == "single":
                # 单式候选集直接进入推荐引擎；预算不得先行淘汰候选。
                mode_candidates = self._normalize_recommendations(
                    candidates
                )
            else:
                mode_candidates = self._run_budget_optimizer(
                    candidates,
                    request,
                )

            recommendations = self._run_recommendation_engine(
'''
    pipeline = replace_once(pipeline, old_optimizer_block, new_optimizer_block,
                            "Pipeline 单式绕过预算优化器")

    # 3) Pipeline：单式结果始终保留，只给每注补充费用字段。
    old_filter_block = '''        # 最终预算安全边界。
        budget = float(request.budget)

        filtered = []
        for item in recommendations:
            cost = self._estimate_recommendation_cost(
                item,
                append=request.append,
            )

            if cost <= budget:
                item["cost"] = cost
                filtered.append(item)

        return {
'''
    new_filter_block = '''        # 单式不按预算删除推荐；预算仅用于金额展示。
        # 胆拖/混合暂时保留原有预算安全边界。
        try:
            budget = float(request.budget)
        except (TypeError, ValueError):
            budget = 0.0

        filtered = []
        for item in recommendations:
            cost = self._estimate_recommendation_cost(
                item,
                append=request.append,
            )

            if isinstance(item, dict):
                item["cost"] = cost

            if (
                str(request.mode).strip().lower() == "single"
                or cost <= budget
            ):
                filtered.append(item)

        return {
'''
    pipeline = replace_once(pipeline, old_filter_block, new_filter_block,
                            "Pipeline 单式取消最终预算过滤")

    # 4) Pipeline.run：单式费用根据 top_n 与追加状态计算，覆盖旧预算输入。
    old_request_validation = '''            pipeline_request.mode = self._normalize_mode(
                pipeline_request.mode
            )

            self._validate_request(
                pipeline_request
            )
'''
    new_request_validation = '''            pipeline_request.mode = self._normalize_mode(
                pipeline_request.mode
            )

            # 单式费用由注数和追加状态计算；旧 budget 参数不再决定推荐数量。
            # 已锁定的 BettingPlan 保留其既定计算结果。
            if (
                pipeline_request.mode == "single"
                and pipeline_request.betting_plan is None
            ):
                try:
                    requested_count = int(pipeline_request.top_n)
                except (TypeError, ValueError):
                    requested_count = 0

                if requested_count > 0:
                    unit_price = 3.0 if pipeline_request.append else 2.0
                    pipeline_request.budget = requested_count * unit_price

            self._validate_request(
                pipeline_request
            )
'''
    pipeline = replace_once(pipeline, old_request_validation, new_request_validation,
                            "Pipeline 单式自动计算费用")

    # 5) App：单式先选模式、追加和注数，金额自动计算；旧模式保留预算输入。
    old_app_flow = '''        budget = self.input_budget()

        append = self.input_append()

        mode = self.input_mode()

        top_n = self.input_top_n()

        return self.run_recommendation(
'''
    new_app_flow = '''        mode = self.input_mode()

        append = self.input_append()

        top_n = self.input_top_n()

        if mode == "single":
            unit_price = 3 if append else 2
            budget = top_n * unit_price
            print(
                f"单式费用计算：{top_n} 注 × {unit_price} 元/注 = {budget} 元"
            )
        else:
            # 胆拖/全部模式保留旧入口；当前开发重点为单式。
            budget = self.input_budget()

        return self.run_recommendation(
'''
    app = replace_once(app, old_app_flow, new_app_flow,
                       "应用层单式金额自动计算")

    # All anchors are verified and transformations are complete before any write.
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = root / "backups" / f"single_count_refactor_{stamp}"
    backup_dir.mkdir(parents=True, exist_ok=False)

    originals = [
        (engine_path, engine_path.read_text(encoding="utf-8")),
        (pipeline_path, pipeline_path.read_text(encoding="utf-8")),
        (app_path, app_path.read_text(encoding="utf-8")),
    ]
    for original_path, content in originals:
        backup_path = backup_dir / original_path.relative_to(root)
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_text(content, encoding="utf-8", newline="")

    engine_path.write_text(engine, encoding="utf-8", newline="")
    pipeline_path.write_text(pipeline, encoding="utf-8", newline="")
    app_path.write_text(app, encoding="utf-8", newline="")

    print("单式按注数推荐补丁已应用。")
    print(f"备份目录：{backup_dir.relative_to(root)}")
    print("已修改：")
    print(f"  - {engine_path.relative_to(root)}")
    print(f"  - {pipeline_path.relative_to(root)}")
    print(f"  - {app_path.relative_to(root)}")
    print("下一步先运行相关测试，再运行完整测试集。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(3)
