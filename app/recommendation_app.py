"""
DLT-LAB V5.0 智能推荐应用
==========================

职责：
1. 读取 data/dlt_history.csv
2. 严格使用最近 1000 期历史数据
3. 接收预算 / 追加 / 投注模式 / TOP N
4. 调用 DLTRecommendationPipeline
5. 输出最终推荐结果

注意：
- 本模块不负责联网抓取。
- 数据更新统一由 app.auto_updater -> crawler.dlt_crawler 完成。
- 推荐分析默认严格要求 1000 期历史数据。
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Callable, Optional


class RecommendationApp:

    VERSION = "1.0.0"

    # DLT-LAB 核心要求：最近 1000 期
    REQUIRED_HISTORY_COUNT = 1000

    DEFAULT_BUDGET = 20
    DEFAULT_APPEND = False
    DEFAULT_MODE = "single"
    DEFAULT_TOP_N = 10

    # 与正式 Pipeline API 默认值保持一致
    DEFAULT_CANDIDATE_COUNT = 10000

    def __init__(
        self,
        data_file: Optional[str | Path] = None,
        pipeline: Any = None,
        required_history_count: int = REQUIRED_HISTORY_COUNT,
        input_func: Callable[[str], str] = input,
    ) -> None:

        self.project_root = Path(__file__).resolve().parents[1]

        self.data_file = (
            Path(data_file)
            if data_file is not None
            else self.project_root / "data" / "dlt_history.csv"
        )

        self.pipeline = pipeline

        self.required_history_count = int(
            required_history_count
        )

        self.input_func = input_func

        self.history: list[dict[str, Any]] = []

        self.latest_issue: Optional[str] = None
        self.next_issue: Optional[str] = None

    # ================================================================
    # 历史数据
    # ================================================================

    def load_history(self) -> list[dict[str, Any]]:
        """
        读取历史开奖数据。

        无论 CSV 原始排序方式如何，
        都按照期号从新到旧排序。

        最终只把最近 1000 期交给推荐系统。
        """

        if not self.data_file.exists():
            raise FileNotFoundError(
                f"历史数据文件不存在：{self.data_file}"
            )

        rows: list[dict[str, Any]] = []

        with self.data_file.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as f:

            reader = csv.DictReader(f)

            for row in reader:

                issue = str(
                    row.get("issue", "")
                ).strip()

                if not issue:
                    continue

                front: list[int] = []
                back: list[int] = []

                for i in range(1, 6):

                    value = str(
                        row.get(f"front{i}", "")
                    ).strip()

                    if not value:
                        raise ValueError(
                            f"期号 {issue} 缺少 front{i}"
                        )

                    front.append(int(value))

                for i in range(1, 3):

                    value = str(
                        row.get(f"back{i}", "")
                    ).strip()

                    if not value:
                        raise ValueError(
                            f"期号 {issue} 缺少 back{i}"
                        )

                    back.append(int(value))

                rows.append(
                    {
                        "issue": issue,
                        "draw_date": str(
                            row.get("draw_date", "")
                        ).strip(),
                        "front": front,
                        "back": back,
                    }
                )

        # ------------------------------------------------------------
        # 按期号倒序
        # ------------------------------------------------------------

        rows.sort(
            key=lambda x: int(x["issue"]),
            reverse=True,
        )

        # ------------------------------------------------------------
        # 严格检查历史数据数量
        # ------------------------------------------------------------

        if len(rows) < self.required_history_count:

            raise ValueError(
                f"历史数据不足 "
                f"{self.required_history_count} 期，"
                f"当前仅有 {len(rows)} 期。"
            )

        # ------------------------------------------------------------
        # 只取最近 1000 期
        # ------------------------------------------------------------

        self.history = rows[
            : self.required_history_count
        ]

        # ------------------------------------------------------------
        # 最新期号
        # ------------------------------------------------------------

        self.latest_issue = str(
            max(
                int(row["issue"])
                for row in self.history
            )
        )

        # 下一期
        self.next_issue = str(
            int(self.latest_issue) + 1
        )

        return self.history

    # ================================================================
    # 历史数据验证
    # ================================================================

    def validate_history(self) -> None:
        """
        验证进入模型的数据。

        必须满足：

        1. 数量与 required_history_count 配置一致
        2. 期号不重复
        3. 从新到旧
        4. 每期前区 5 个
        5. 每期后区 2 个
        """

        if len(self.history) != self.required_history_count:

            raise ValueError(
                f"推荐分析必须使用 "
                f"{self.required_history_count} 期历史数据，"
                f"当前为 {len(self.history)} 期。"
            )

        issues = [
            str(row["issue"])
            for row in self.history
        ]

        # 重复期号
        if len(set(issues)) != len(issues):

            raise ValueError(
                "历史数据存在重复期号，"
                "禁止进入推荐流程。"
            )

        # 排序检查
        numeric_issues = [
            int(issue)
            for issue in issues
        ]

        if numeric_issues != sorted(
            numeric_issues,
            reverse=True,
        ):

            raise ValueError(
                "历史数据没有按照最新期号到最旧期号排序。"
            )

        # 开奖号码结构检查
        for row in self.history:

            if len(row["front"]) != 5:

                raise ValueError(
                    f"期号 {row['issue']} "
                    "前区号码数量不是 5 个。"
                )

            if len(row["back"]) != 2:

                raise ValueError(
                    f"期号 {row['issue']} "
                    "后区号码数量不是 2 个。"
                )

    # ================================================================
    # 用户输入：预算
    # ================================================================

    def input_budget(self) -> int:

        while True:

            raw = self.input_func(
                f"请输入本次预算金额"
                f"（元，默认 {self.DEFAULT_BUDGET}）："
            ).strip()

            if not raw:
                return self.DEFAULT_BUDGET

            try:

                budget = int(raw)

            except ValueError:

                print(
                    "✗ 预算必须输入整数。"
                )

                continue

            if budget <= 0:

                print(
                    "✗ 预算必须大于 0。"
                )

                continue

            return budget

    # ================================================================
    # 用户输入：追加
    # ================================================================

    def input_append(self) -> bool:

        raw = self.input_func(
            "是否追加？[y/N]："
        ).strip().lower()

        return raw in {
            "y",
            "yes",
            "1",
            "是",
            "追加",
        }

    # ================================================================
    # 用户输入：投注模式
    # ================================================================

    def input_mode(self) -> str:

        print()
        print("投注模式：")
        print("  1. 单式")
        print("  2. 胆拖")
        print("  3. 全部")

        raw = self.input_func(
            "请选择 [1-3，默认 1]："
        ).strip()

        if raw in {
            "2",
            "胆拖",
            "dantuo",
        }:

            return "dantuo"

        if raw in {
            "3",
            "全部",
            "all",
        }:

            return "all"

        return "single"

    # ================================================================
    # 用户输入：TOP N
    # ================================================================

    def input_top_n(self) -> int:

        raw = self.input_func(
            f"推荐注数 TOP N"
            f"（默认 {self.DEFAULT_TOP_N}）："
        ).strip()

        if not raw:
            return self.DEFAULT_TOP_N

        try:

            value = int(raw)

            if value > 0:
                return value

        except ValueError:
            pass

        print(
            "输入无效，使用默认 TOP N=10。"
        )

        return self.DEFAULT_TOP_N

    # ================================================================
    # Pipeline
    # ================================================================

    def _create_pipeline(self) -> Any:

        if self.pipeline is not None:
            return self.pipeline

        from recommend.dlt_recommendation_pipeline import (
            DLTRecommendationPipeline
        )

        self.pipeline = (
            DLTRecommendationPipeline()
        )

        return self.pipeline

    # ================================================================
    # 执行推荐
    # ================================================================

    def run_recommendation(
        self,
        budget: int,
        append: bool,
        mode: str,
        top_n: int = DEFAULT_TOP_N,
        candidate_count: int = DEFAULT_CANDIDATE_COUNT,
    ) -> Any:

        if not self.history:
            self.load_history()

        # 推荐前再次强制验证
        self.validate_history()

        print()
        print(
            "DLT-LAB 正在进行智能分析"
        )
        print("=" * 72)

        print(
            f"分析历史数据："
            f"{len(self.history)}期"
            f"（最近{self.required_history_count}期）"
        )

        print(
            f"最新历史期号："
            f"{self.latest_issue}"
        )

        print(
            f"目标期号："
            f"{self.next_issue}"
        )

        print(
            f"预算金额：{budget}元"
        )

        print(
            f"是否追加："
            f"{'是' if append else '否'}"
        )

        print(
            f"投注模式：{mode}"
        )

        print(
            f"候选生成数量："
            f"{candidate_count}"
        )

        print("=" * 72)

        pipeline = self._create_pipeline()

        result = pipeline.run(
            history=self.history,
            budget=budget,
            append=append,
            mode=mode,
            top_n=top_n,
            candidate_count=candidate_count,
        )

        self._print_result(result)

        return result

    # ================================================================
    # 结果输出
    # ================================================================

    @staticmethod
    def _get_value(
        obj: Any,
        key: str,
        default: Any = None,
    ) -> Any:

        if isinstance(obj, dict):

            return obj.get(
                key,
                default,
            )

        return getattr(
            obj,
            key,
            default,
        )

    def _print_result(
        self,
        result: Any,
    ) -> None:

        success = self._get_value(
            result,
            "success",
            True,
        )

        if not success:

            print()
            print("✗ 推荐流程失败")

            errors = self._get_value(
                result,
                "errors",
                [],
            )

            for error in errors or []:

                print(
                    f"  - {error}"
                )

            return

        recommendations = self._get_value(
            result,
            "recommendations",
            [],
        )

        print()
        print("=" * 72)
        print("DLT-LAB TOP 推荐结果")
        print("=" * 72)

        print(
            f"目标期号：{self.next_issue}"
        )

        print(
            f"推荐数量："
            f"{len(recommendations)}"
        )

        for index, item in enumerate(
            recommendations,
            1,
        ):

            front = self._get_value(
                item,
                "front",
                [],
            )

            back = self._get_value(
                item,
                "back",
                [],
            )

            score = self._get_value(
                item,
                "final_score",
                self._get_value(
                    item,
                    "score",
                    "",
                ),
            )

            front_text = " ".join(
                f"{int(number):02d}"
                for number in front
            )

            back_text = " ".join(
                f"{int(number):02d}"
                for number in back
            )

            line = (
                f"{index:02d}. "
                f"前区 [{front_text}] "
                f"后区 [{back_text}]"
            )

            if score != "":
                line += (
                    f"  评分：{score}"
                )

            print(line)

        print("=" * 72)

    # ================================================================
    # 应用入口
    # ================================================================

    def run(self) -> Any:

        # 启动推荐页面时再次读取配置数量的最新历史期数
        self.load_history()

        self.validate_history()

        print()
        print(
            "DLT-LAB V5.0 智能推荐系统"
        )
        print("=" * 72)

        print(
            f"当前历史数据："
            f"{len(self.history)}期"
        )

        print(
            f"最新期号："
            f"{self.latest_issue}"
        )

        print(
            f"下一推荐期："
            f"{self.next_issue}"
        )

        mode = self.input_mode()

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
            budget=budget,
            append=append,
            mode=mode,
            top_n=top_n,
            candidate_count=self.DEFAULT_CANDIDATE_COUNT,
        )


__all__ = [
    "RecommendationApp"
]


if __name__ == "__main__":
    app = RecommendationApp()
    app.run()
