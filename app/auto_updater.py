from __future__ import annotations
import csv, sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

VERSION = "1.0.1"

@dataclass
class UpdateResult:
    success: bool
    updated: bool
    local_latest: Optional[str] = None
    remote_latest: Optional[str] = None
    history_count: int = 0
    message: str = ""
    error: Optional[str] = None

class AutoUpdater:
    VERSION = VERSION
    def __init__(self, project_root: str | Path | None = None):
        self.project_root = Path(project_root) if project_root else Path(__file__).resolve().parents[1]
        self.csv_path = self.project_root / "data" / "dlt_history.csv"

    def check_and_update(self) -> UpdateResult:
        before = self._get_local_latest_issue()
        try:
            if str(self.project_root) not in sys.path:
                sys.path.insert(0, str(self.project_root))
            from crawler.dlt_crawler import update_history
            update_history(keep_count=1000)
            after = self._get_local_latest_issue()
            count = self._get_history_count()
            if after is None:
                return UpdateResult(False, False, before, None, count, "更新后未检测到有效历史数据", "local history is empty")
            changed = self._issue_changed(before, after)
            return UpdateResult(True, changed, after, after, count,
                                "发现新数据并已自动更新" if changed else "数据已是最新，无需更新")
        except Exception as exc:
            return UpdateResult(False, False, before, None, self._get_history_count(), "自动更新失败", f"{type(exc).__name__}: {exc}")

    def update(self) -> UpdateResult:
        return self.check_and_update()

    def _get_local_latest_issue(self) -> Optional[str]:
        if not self.csv_path.exists():
            return None
        issues = []
        try:
            with self.csv_path.open("r", encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    issue = str(row.get("issue", "")).strip()
                    if issue:
                        try: issues.append(int(issue))
                        except ValueError: pass
        except OSError:
            return None
        return str(max(issues)) if issues else None

    def _get_history_count(self) -> int:
        if not self.csv_path.exists(): return 0
        try:
            with self.csv_path.open("r", encoding="utf-8-sig", newline="") as f:
                return sum(1 for row in csv.DictReader(f) if str(row.get("issue", "")).strip())
        except OSError:
            return 0

    @staticmethod
    def _issue_changed(before: Optional[str], after: Optional[str]) -> bool:
        if after is None: return False
        if before is None: return True
        try: return int(after) > int(before)
        except ValueError: return after != before

if __name__ == "__main__":
    r = AutoUpdater().check_and_update()
    print(r.message)
    print(f"最新期号：{r.local_latest or '未知'}")
    print(f"历史期数：{r.history_count}")
    if r.error: print(f"错误：{r.error}")
    raise SystemExit(0 if r.success else 1)
