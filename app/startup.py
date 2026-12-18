"""
DLT-LAB V5.0 启动入口
=====================

启动流程：

1. 自动检查大乐透历史数据
2. 有更新 -> 自动更新
3. 无更新 -> 使用本地数据
4. 严格检查历史数据必须为500期
5. 进入智能推荐页面

数据更新唯一入口：

    crawler.dlt_crawler.update_history()
"""

from __future__ import annotations

import sys
import csv
from pathlib import Path
from typing import Any, Optional

# ================================================================
# DLT-LAB 项目根目录加入 Python 模块搜索路径
# 解决：
# python app/startup.py
# 时无法找到 app / crawler / recommend 等项目模块的问题
# ================================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
   sys.path.insert(0, str(PROJECT_ROOT))


class Startup:

    VERSION = "1.0.0"

    # DLT-LAB 强制使用最近500期
    REQUIRED_HISTORY_COUNT = 500

    def __init__(
        self,
        project_root: Optional[str | Path] = None,
        updater: Any = None,
        app_factory: Any = None,
    ) -> None:

        self.project_root = (
            Path(project_root).resolve()
        if project_root is not None
            else PROJECT_ROOT
        )

        self.data_file = (
            self.project_root
            / "data"
            / "dlt_history.csv"
        )

        self.updater = updater
        self.app_factory = app_factory

    # ================================================================
    # 自动更新器
    # ================================================================

    def _create_updater(self) -> Any:

        if self.updater is not None:
            return self.updater

        from app.auto_updater import AutoUpdater

        self.updater = AutoUpdater(
            project_root=self.project_root
        )

        return self.updater

    # ================================================================
    # 推荐应用
    # ================================================================

    def _create_app(self) -> Any:

        if self.app_factory is not None:

            return self.app_factory(
                self.data_file
            )

        from app.recommendation_app import (
            RecommendationApp
        )

        return RecommendationApp(
            data_file=self.data_file,
            required_history_count=500,
        )

    # ================================================================
    # 读取历史数据
    # ================================================================

    def load_history(self) -> list[dict[str, Any]]:

        if not self.data_file.exists():

            raise FileNotFoundError(
                f"历史数据文件不存在："
                f"{self.data_file}"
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

                if issue:
                    rows.append(row)

        # 按最新期号排序
        rows.sort(
            key=lambda x: int(
                str(x["issue"])
            ),
            reverse=True,
        )

        # ============================================================
        # 强制500期
        # ============================================================

        if len(rows) != self.REQUIRED_HISTORY_COUNT:

            raise ValueError(
                "DLT-LAB 历史数据数量异常："
                f"要求最近 "
                f"{self.REQUIRED_HISTORY_COUNT} 期，"
                f"当前为 {len(rows)} 期。"
            )

        # ============================================================
        # 重复期号
        # ============================================================

        issues = [
            str(row["issue"]).strip()
            for row in rows
        ]

        if len(set(issues)) != len(issues):

            raise ValueError(
                "DLT-LAB 历史数据存在重复期号。"
            )

        return rows

    # ================================================================
    # 启动
    # ================================================================

    def run(self) -> Any:

        print()
        print(
            "DLT-LAB V5.0"
        )
        print("=" * 72)

        print(
            "正在检查大乐透历史数据更新……"
        )

        updater = self._create_updater()

        result = (
            updater.check_and_update()
        )

        # ============================================================
        # 自动更新失败
        # ============================================================

        if not getattr(
            result,
            "success",
            False,
        ):

            print(
                "✗ 数据自动更新检查失败"
            )

            print(
                f"原因："
                f"{getattr(result, 'message', '')}"
            )

            error = getattr(
                result,
                "error",
                None,
            )

            if error:

                print(
                    f"错误：{error}"
                )

            print(
                "为避免使用过期数据，"
                "本次不进入推荐页面。"
            )

            return None

        # ============================================================
        # 更新结果
        # ============================================================

        if getattr(
            result,
            "updated",
            False,
        ):

            print(
                "✓ 发现新数据并已自动更新"
            )

        else:

            print(
                "✓ 没有新数据，"
                "继续使用本地历史数据"
            )

        # ============================================================
        # 严格读取500期
        # ============================================================

        rows = self.load_history()

        latest_issue = max(
            int(row["issue"])
            for row in rows
        )

        next_issue = (
            latest_issue + 1
        )

        print(
            f"✓ 历史数据正常："
            f"{len(rows)}期"
        )

        print(
            f"最新期号："
            f"{latest_issue}"
        )

        print(
            f"待推荐期："
            f"{next_issue}"
        )

        print(
            "✓ 将使用最近500期历史数据"
            "进行学习和分析"
        )

        print(
            "✓ 历史数据检查通过，"
            "进入智能推荐系统"
        )

        # ============================================================
        # 进入推荐应用
        # ============================================================

        app = self._create_app()

        return app.run()


def main() -> Any:

    return Startup().run()


if __name__ == "__main__":

    main()