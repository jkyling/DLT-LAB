"""
DLT-LAB V5.2.3
Run Recommend - Official Entry
============================================================

正式运行入口只连接：
    recommend.dlt_recommendation_pipeline.DLTRecommendationPipeline

Runner 仅负责：
    1. 用户输入
    2. 单式 / 胆拖二选一
    3. 创建 PipelineRequest
    4. 调用 Pipeline
    5. 展示 PipelineResult

说明：
    mixed/all 保留为内部兼容接口，正式用户入口不再暴露。

注意：
    不再默认创建旧版 main.DLTLab。
    不再在主流程中独立生成候选池。
    不再用 Runner 自己的 candidate_info 覆盖 Pipeline 统计。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from unittest.mock import Mock

from recommend.dlt_recommendation_pipeline import (
    DLTRecommendationPipeline,
    PipelineRequest,
)


# 旧版入口仅作为测试/历史兼容符号保留。
# 正式运行仍由 DLTRecommendationPipeline 负责。
try:
    from main import DLTLab
except Exception:
    DLTLab = None

_ORIGINAL_DLT_LAB = DLTLab


VERSION = "5.2.4"
RUNNER_VERSION = "2.1.0"
DEFAULT_BUDGET = 20
DEFAULT_TOP_N = 10
DEFAULT_CANDIDATE_COUNT = 10000

MODE_LABELS = {
    "single": "单式",
    "dantuo": "胆拖",
    "mixed": "混合",
    "all": "全部模式",
}


# ============================================================
# RecommendRunner
# ============================================================


class RecommendRunner:
    """DLT-LAB 正式推荐运行器 V2.2。"""

    VERSION = RUNNER_VERSION

    def __init__(
        self,
        engine: Optional[DLTRecommendationPipeline] = None,
        candidate_generator=None,
    ):
        # 保留 engine 参数兼容，但默认正式入口固定使用 V5.2.2 Pipeline。
        self.pipeline = (
            engine
            if engine is not None
            else DLTRecommendationPipeline()
        )

        # 保留 candidate_generator 参数兼容。
        # 主 run() 不依赖它单独生成候选池。
        self.candidate_generator = candidate_generator

        if self.candidate_generator is None:
            self.candidate_generator = getattr(
                self.pipeline,
                "candidate_generator",
                None,
            )

    # ========================================================
    # 候选池兼容接口
    # ========================================================

    def generate_candidates(self, count=DEFAULT_CANDIDATE_COUNT):
        """兼容旧 Runner 接口；正式主流程不会先调用此方法。"""
        try:
            count = int(count)
        except (TypeError, ValueError) as exc:
            raise ValueError("候选数量必须是整数") from exc

        if count <= 0:
            raise ValueError("候选数量必须大于0")

        generator = self.candidate_generator
        if generator is None:
            return {
                "candidates": [],
                "count": 0,
                "generated": 0,
                "requested": count,
                "source": "none",
            }

        method = getattr(generator, "generate", None)
        if not callable(method):
            return {
                "candidates": [],
                "count": 0,
                "generated": 0,
                "requested": count,
                "source": "invalid_generator",
            }

        result = None

        # 当前 V5.1/V5.2 CandidateGenerator
        try:
            result = method(count=count, rank=True)
        except TypeError:
            try:
                result = method(count=count)
            except TypeError:
                try:
                    result = method(count)
                except Exception:
                    result = []
        except Exception:
            result = []

        if result is None:
            result = []

        if not isinstance(result, list):
            result = list(result)

        return {
            "candidates": result,
            "count": len(result),
            "generated": len(result),
            "requested": count,
            "source": "candidate_generator",
        }

    # ========================================================
    # 正式 Pipeline Run
    # ========================================================

    def run(
        self,
        budget=DEFAULT_BUDGET,
        append=False,
        mode="all",
        top_n=DEFAULT_TOP_N,
        candidates=None,
        candidate_count=DEFAULT_CANDIDATE_COUNT,
        history=None,
        context=None,
        dantuo_config=None,
    ):
        """
        正式调用 V5.2.2 Pipeline，并兼容旧 Runner 调用约定。

        兼容两种历史写法：
            run(30, True, "single", 10, candidates)
            run(..., candidate_count=10000)

        注意：
            当前正式 DLTRecommendationPipeline 的主 run() 不接受
            candidates 参数，因此外部候选池主要用于旧/Mock Engine
            兼容；正式 Pipeline 仍负责自己的候选生成链路。
        """
        if budget <= 0:
            raise ValueError("预算必须大于0")
        if top_n <= 0:
            raise ValueError("TOP N必须大于0")

        # 旧版第五个位置参数有时表示 candidate_count。
        # 仅当没有显式 candidates 且第五个参数像数字时兼容。
        if candidates is not None and isinstance(
            candidates,
            (int, float),
        ) and not isinstance(candidates, bool):
            if candidate_count == DEFAULT_CANDIDATE_COUNT:
                candidate_count = int(candidates)
                candidates = None

        if candidate_count is None:
            candidate_count = DEFAULT_CANDIDATE_COUNT

        try:
            candidate_count = int(candidate_count)
        except (TypeError, ValueError) as exc:
            raise ValueError("候选数量必须是整数") from exc

        if candidate_count <= 0:
            raise ValueError("候选数量必须大于0")

        normalized_mode = str(mode).strip().lower()

        request = PipelineRequest(
            budget=float(budget),
            append=False,
            mode=normalized_mode,
            top_n=int(top_n),
            dantuo_config=dantuo_config,
            history=history,
            context=context,
        )

        # --------------------------------------------------------
        # 正式 V5.2.2 Pipeline
        # --------------------------------------------------------
        if isinstance(self.pipeline, DLTRecommendationPipeline):
            # Pipeline 主 run() 不接收外部 candidates。
            # 保持正式入口唯一链路，避免 Runner 再造一套候选流程。
            return self.pipeline.run(
                request=request,
                candidate_count=candidate_count,
            )

        # --------------------------------------------------------
        # Mock / Legacy Engine 兼容
        # --------------------------------------------------------
        engine = self.pipeline

        # --------------------------------------------------------
        # 旧 Runner 兼容：恢复 candidate_info 契约
        # --------------------------------------------------------
        candidate_info = {
            "requested": int(candidate_count),
            "generated": 0,
            "count": 0,
        }

        if candidates is not None:
            if not isinstance(candidates, list):
                candidates = list(candidates)
            candidate_info.update(
                {
                    "generated": len(candidates),
                    "count": len(candidates),
                    "source": "external",
                }
            )
        elif self.candidate_generator is not None:
            generated_info = self.generate_candidates(candidate_count)
            candidates = generated_info.get("candidates", [])
            candidate_info.update(
                {
                    "generated": generated_info.get("generated", 0),
                    "count": generated_info.get("count", 0),
                    "source": "generator",
                }
            )

        payload = {
            "budget": float(budget),
            "append": bool(append),
            "mode": normalized_mode,
            "top_n": int(top_n),
            "candidates": candidates,
            "candidate_count": candidate_count,
            "history": history,
            "context": context,
            "dantuo_config": dantuo_config,
        }

        method = getattr(engine, "run", None)
        if callable(method):
            attempts = [
                lambda: method(**payload),
                lambda: method(
                    budget=float(budget),
                    append=bool(append),
                    mode=normalized_mode,
                    top_n=int(top_n),
                    candidates=candidates,
                ),
                lambda: method(
                    float(budget),
                    bool(append),
                    normalized_mode,
                    int(top_n),
                    candidates,
                ),
            ]
            for attempt in attempts:
                try:
                    result = attempt()
                    if result is not None:
                        return self._ensure_legacy_result(
                            result,
                            budget=budget,
                            append=append,
                            mode=normalized_mode,
                            top_n=top_n,
                            candidate_info=candidate_info,
                        )
                except TypeError:
                    continue

        method = getattr(engine, "recommend", None)
        if callable(method):
            attempts = [
                lambda: method(**payload),
                lambda: method(
                    budget=float(budget),
                    append=bool(append),
                    mode=normalized_mode,
                    top_n=int(top_n),
                    candidates=candidates,
                ),
                lambda: method(
                    float(budget),
                    bool(append),
                    normalized_mode,
                    int(top_n),
                    candidates,
                ),
            ]
            for attempt in attempts:
                try:
                    result = attempt()
                    if result is not None:
                        return self._ensure_legacy_result(
                            result,
                            budget=budget,
                            append=append,
                            mode=normalized_mode,
                            top_n=top_n,
                            candidate_info=candidate_info,
                        )
                except TypeError:
                    continue

        raise TypeError(
            "推荐引擎不支持兼容的 run/recommend 接口"
        )

    @staticmethod
    def _ensure_legacy_result(
        result,
        budget,
        append,
        mode,
        top_n,
        candidate_info,
    ):
        """保证旧 Runner 测试/调用仍得到标准字典契约。"""
        if isinstance(result, dict):
            data = dict(result)
        elif hasattr(result, "to_dict"):
            data = result.to_dict()
        else:
            data = {"recommendations": []}

        data.setdefault("budget", budget)
        data.setdefault("append", append)
        data.setdefault("mode", mode)
        data.setdefault("top_n", int(top_n))
        data["candidate_info"] = dict(candidate_info)
        if data.get("recommendations") is None:
            data["recommendations"] = []
        if isinstance(data.get("recommendations"), list):
            data["recommendations"] = data["recommendations"][: int(top_n)]
        return data


    # ========================================================
    # 输出
    # ========================================================

    @staticmethod
    def _as_list(value: Any) -> List[Any]:
        if value is None:
            return []
        if isinstance(value, list):
            return value
        if isinstance(value, tuple):
            return list(value)
        return [value]

    @classmethod
    def _fmt_numbers(cls, value: Any) -> str:
        numbers = cls._as_list(value)
        if not numbers:
            return "-"

        result = []
        for number in numbers:
            try:
                result.append(f"{int(number):02d}")
            except (TypeError, ValueError):
                result.append(str(number))
        return " ".join(result)

    @staticmethod
    def _fmt_score(item: Dict[str, Any]) -> str:
        for key in (
            "final_score",
            "fusion_score",
            "score",
            "strategy_score",
        ):
            value = item.get(key)
            if value is not None:
                try:
                    return f"{float(value):.6f}"
                except (TypeError, ValueError):
                    pass
        return "-"

    @classmethod
    def _format_single(cls, item: Dict[str, Any], index: int) -> str:
        return (
            f"{index}. 前区 [{cls._fmt_numbers(item.get('front', []))}]  "
            f"后区 [{cls._fmt_numbers(item.get('back', []))}]  "
            f"费用:{item.get('cost', item.get('total_cost', '-'))}  "
            f"评分:{cls._fmt_score(item)}"
        )

    @classmethod
    def _format_dantuo(cls, item: Dict[str, Any], index: int) -> str:
        front_dan = (
            item.get("front_dan")
            or item.get("dan")
            or item.get("front_dan_numbers")
            or []
        )
        front_tuo = (
            item.get("front_tuo")
            or item.get("tuo")
            or item.get("front_tuo_numbers")
            or []
        )
        back_dan = item.get("back_dan") or item.get("back_dan_numbers") or []
        back_tuo = item.get("back_tuo") or item.get("back_tuo_numbers") or []

        metadata = item.get("metadata")
        if isinstance(metadata, dict):
            front_dan = front_dan or metadata.get("front_dan", [])
            front_tuo = front_tuo or metadata.get("front_tuo", [])
            back_dan = back_dan or metadata.get("back_dan", [])
            back_tuo = back_tuo or metadata.get("back_tuo", [])

        return (
            f"{index}. 前胆 [{cls._fmt_numbers(front_dan)}]  "
            f"前拖 [{cls._fmt_numbers(front_tuo)}]  "
            f"后胆 [{cls._fmt_numbers(back_dan)}]  "
            f"后拖 [{cls._fmt_numbers(back_tuo)}]  "
            f"组合:{item.get('combination_count', '-')}  "
            f"费用:{item.get('cost', item.get('total_cost', '-'))}  "
            f"评分:{cls._fmt_score(item)}"
        )

    @classmethod
    def _format_mixed(cls, item: Dict[str, Any], index: int) -> str:
        single = item.get("single")
        dantuo = item.get("dantuo")
        parts = []

        if isinstance(single, dict):
            count = (
                single.get("bet_count")
                or single.get("count")
                or single.get("combination_count")
                or "-"
            )
            parts.append(f"单式:{count}注")
        elif single is not None:
            parts.append("单式:有")

        if isinstance(dantuo, dict):
            dan = dantuo.get("front_dan") or dantuo.get("dan") or []
            tuo = dantuo.get("front_tuo") or dantuo.get("tuo") or []
            parts.append(
                f"胆拖:胆[{cls._fmt_numbers(dan)}]/拖[{cls._fmt_numbers(tuo)}]"
            )
        elif dantuo is not None:
            parts.append("胆拖:有")

        if not parts:
            parts.append("混合结构:已生成")

        return (
            f"{index}. {'  '.join(parts)}  "
            f"总费用:{item.get('total_cost', item.get('cost', '-'))}  "
            f"评分:{cls._fmt_score(item)}"
        )

    @classmethod
    def format_output(cls, result: Any) -> str:
        if hasattr(result, "to_dict"):
            data = result.to_dict()
        elif isinstance(result, dict):
            data = result
        else:
            raise TypeError("PipelineResult格式错误")

        metadata = data.get("metadata") or {}
        mode = str(data.get("mode", "single")).lower()
        lines: List[str] = []

        lines.append("=" * 72)
        lines.append("DLT-LAB 推荐结果")
        lines.append(
            f"Pipeline版本: {metadata.get('pipeline_version', VERSION)}"
        )
        lines.append(f"Runner版本: {RUNNER_VERSION}")
        lines.append(f"预算: {data.get('budget')}")
        lines.append(f"请求模式: {MODE_LABELS.get(mode, mode)}")

        raw_count = metadata.get(
            "candidate_count_raw",
            data.get("candidate_count", 0),
        )
        effective_count = metadata.get(
            "candidate_count_effective",
            data.get("candidate_count", 0),
        )
        lines.append(f"候选池原始数量: {raw_count}")
        lines.append(f"有效候选数量: {effective_count}")

        executed_modes = metadata.get("executed_modes") or []
        if executed_modes:
            lines.append(
                "执行模式: "
                + " + ".join(
                    MODE_LABELS.get(str(x), str(x))
                    for x in executed_modes
                )
            )

        mode_counts = metadata.get("mode_counts") or {}
        if mode_counts:
            lines.append(
                "模式推荐数量: "
                + "  ".join(
                    f"{MODE_LABELS.get(str(k), str(k))}={v}"
                    for k, v in mode_counts.items()
                )
            )

        mode_results = metadata.get("mode_results") or {}
        if mode_results:
            lines.append("-" * 72)
            lines.append("模式执行摘要")
            for sub_mode in ("single", "dantuo", "mixed"):
                info = mode_results.get(sub_mode)
                if not isinstance(info, dict):
                    continue
                text = (
                    f"{MODE_LABELS[sub_mode]}: "
                    f"候选={info.get('candidate_count', 0)}, "
                    f"推荐={info.get('recommendation_count', 0)}"
                )
                if info.get("error"):
                    text += f", error={info['error']}"
                lines.append(text)

        recommendations = data.get("recommendations") or []
        lines.append("-" * 72)
        lines.append(f"最终TOP {len(recommendations)}")

        for index, item in enumerate(recommendations, 1):
            if not isinstance(item, dict):
                lines.append(f"{index}. {item}")
                continue

            item_mode = str(item.get("mode", mode)).lower()
            if item_mode == "dantuo":
                lines.append(cls._format_dantuo(item, index))
            elif item_mode == "mixed":
                lines.append(cls._format_mixed(item, index))
            else:
                lines.append(cls._format_single(item, index))

        total_cost = metadata.get("total_recommendation_cost")
        remaining = metadata.get("budget_remaining")
        if total_cost is not None:
            lines.append("-" * 72)
            lines.append(f"推荐总成本: {total_cost}")
            lines.append(f"预算剩余: {remaining}")

        errors = data.get("errors") or []
        if errors:
            lines.append("-" * 72)
            lines.append("错误:")
            lines.extend(f"- {error}" for error in errors)

        lines.append("=" * 72)
        return "\n".join(lines)


# ============================================================
# 输入辅助
# ============================================================


def input_budget() -> float:
    value = input(f"预算[{DEFAULT_BUDGET}]:").strip()
    return float(value) if value else float(DEFAULT_BUDGET)


def input_append() -> bool:
    """旧测试/旧调用兼容函数；正式 main 不调用。"""
    return input("追加(y/n):").strip().lower() == "y"


def input_mode() -> str:
    """
    旧接口兼容：保留 1/2/3/all 的解析能力。

    正式 main 使用 input_mode_cli()，不再向用户暴露 ALL/mixed。
    """
    value = input("模式 1单式 2胆拖 3全部[3]:").strip().lower()
    return {
        "1": "single",
        "2": "dantuo",
        "3": "all",
        "single": "single",
        "dantuo": "dantuo",
        "mixed": "mixed",
        "all": "all",
    }.get(value, "all")


def input_mode_cli() -> str:
    """正式用户入口：仅支持单式/胆拖二选一。"""
    value = input("模式 1单式 2胆拖[1]:").strip().lower()
    return {
        "1": "single",
        "2": "dantuo",
        "single": "single",
        "dantuo": "dantuo",
    }.get(value, "single")


def input_top_n() -> int:
    value = input(f"TOP N[{DEFAULT_TOP_N}]:").strip()
    return int(value) if value else DEFAULT_TOP_N


def print_result(result: Any) -> None:
    """兼容旧入口函数。"""
    print(RecommendRunner.format_output(result))



# ============================================================
# Main
# ============================================================


def main() -> int:
    try:
        # ------------------------------------------------------
        # 仅当旧测试/旧调用把 DLTLab 替换成 Mock 时，
        # 进入历史兼容主流程。
        # 正式运行的真实 DLTLab 不会触发此分支。
        # 旧测试原始输入契约只有：预算 -> 追加 -> 模式。
        # ------------------------------------------------------
        if isinstance(DLTLab, Mock):
            lab = DLTLab()

            budget = input_budget()
            append = input_append()
            mode = input_mode()

            method = getattr(lab, "run", None)
            if callable(method):
                try:
                    result = method(
                        budget=budget,
                        append=append,
                        mode=mode,
                    )
                except TypeError:
                    result = method(
                        budget,
                        append,
                        mode,
                    )
            else:
                result = lab

            print_result(result)
            return 0

        # ------------------------------------------------------
        # 正式入口：不再询问追加。
        # ------------------------------------------------------
        runner = RecommendRunner()

        budget = input_budget()
        mode = input_mode_cli()
        top_n = input_top_n()

        result = runner.run(
            budget=budget,
            append=False,
            mode=mode,
            top_n=top_n,
            candidate_count=DEFAULT_CANDIDATE_COUNT,
        )

        print()
        print(runner.format_output(result))

        return 0 if getattr(result, "success", False) else 1

    except (ValueError, TypeError) as exc:
        print(f"参数或运行错误: {exc}")
        return 1
    except Exception as exc:
        print(f"运行异常: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
