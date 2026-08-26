"""
DLT-LAB V5.0
Feature Adapter

职责：
1. 将已有 analysis 模块统一包装
2. 将不同模型输出转换为统一结构
3. 不修改原有 analysis 模块
4. 为 Model Registry 提供统一接口
5. 支持模块不存在时的安全降级
6. 支持后续增加 Bayesian / Monte Carlo / Combination Probability

统一输出结构：

{
    "model_name": "...",
    "version": "...",
    "features": {...},
    "metadata": {...}
}

适配器原则：

FeaturePipeline
      ↓
FeatureAdapter
      ↓
Analysis Models
      ↓
统一 Feature
      ↓
Model Registry
"""

from __future__ import annotations

import importlib
from typing import Any, Callable, Dict, Iterable, List, Optional


class FeatureAdapterError(Exception):
    """Feature Adapter 基础异常。"""


class FeatureAdapter:
    """
    DLT-LAB 特征适配器。

    可以注册：
        1. Python callable
        2. analysis 模块
        3. 已实例化对象

    Adapter 不负责模型评分。
    它只负责：
        输入 → 调用分析模块 → 统一输出
    """

    VERSION = "1.0.0"

    def __init__(
        self,
        pipeline=None,
    ):
        self.pipeline = pipeline

        self._adapters: Dict[
            str,
            Dict[str, Any]
        ] = {}

    # =========================================================
    # 注册
    # =========================================================

    def register(
        self,
        name: str,
        adapter: Any,
        *,
        version: str = "1.0.0",
        enabled: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        注册一个分析模块。

        adapter 可以是：

        callable
        object
        module
        """

        if not name:
            raise ValueError(
                "adapter名称不能为空"
            )

        if adapter is None:
            raise ValueError(
                "adapter不能为空"
            )

        self._adapters[name] = {
            "adapter": adapter,
            "version": version,
            "enabled": enabled,
            "metadata": metadata or {},
        }

    def unregister(
        self,
        name: str,
    ) -> bool:
        """注销适配器。"""

        if name not in self._adapters:
            return False

        del self._adapters[name]

        return True

    def enable(
        self,
        name: str,
    ) -> None:

        if name not in self._adapters:
            raise KeyError(
                f"未知Adapter: {name}"
            )

        self._adapters[name]["enabled"] = True

    def disable(
        self,
        name: str,
    ) -> None:

        if name not in self._adapters:
            raise KeyError(
                f"未知Adapter: {name}"
            )

        self._adapters[name]["enabled"] = False

    # =========================================================
    # 查询
    # =========================================================

    def names(
        self,
        enabled_only: bool = False,
    ) -> List[str]:

        if not enabled_only:
            return list(
                self._adapters.keys()
            )

        return [
            name
            for name, item
            in self._adapters.items()
            if item["enabled"]
        ]

    def count(
        self,
        enabled_only: bool = False,
    ) -> int:

        return len(
            self.names(
                enabled_only=enabled_only
            )
        )

    # =========================================================
    # 模块加载
    # =========================================================

    @staticmethod
    def load_module(
        module_path: str,
    ) -> Any:
        """
        动态加载模块。

        示例：

        adapter.load_module(
            "analysis.hot_cold"
        )
        """

        if not module_path:
            raise ValueError(
                "module_path不能为空"
            )

        return importlib.import_module(
            module_path
        )

    # =========================================================
    # 调用辅助
    # =========================================================

    @staticmethod
    def _call_callable(
        adapter: Callable,
        history=None,
        features=None,
        candidate=None,
    ) -> Any:
        """
        尝试兼容不同历史分析模块的调用方式。

        优先：

        callable(
            history=...,
            features=...,
            candidate=...
        )

        如果不支持，则逐级降级。
        """

        attempts = [
            {
                "history": history,
                "features": features,
                "candidate": candidate,
            },
            {
                "history": history,
                "features": features,
            },
            {
                "history": history,
            },
            {
                "features": features,
            },
            {
                "candidate": candidate,
            },
            {},
        ]

        last_error = None

        for kwargs in attempts:

            clean_kwargs = {
                key: value
                for key, value
                in kwargs.items()
                if value is not None
            }

            try:
                return adapter(
                    **clean_kwargs
                )

            except TypeError as exc:
                last_error = exc

        if last_error:
            raise last_error

        return None

    def _execute(
        self,
        adapter: Any,
        history=None,
        features=None,
        candidate=None,
    ) -> Any:
        """
        执行实际分析模块。
        """

        # -----------------------------------------------------
        # callable
        # -----------------------------------------------------

        if callable(adapter):

            return self._call_callable(
                adapter,
                history=history,
                features=features,
                candidate=candidate,
            )

        # -----------------------------------------------------
        # 对象方法
        # -----------------------------------------------------

        method_names = [
            "extract",
            "analyze",
            "calculate",
            "build",
            "transform",
            "run",
            "process",
        ]

        for method_name in method_names:

            method = getattr(
                adapter,
                method_name,
                None,
            )

            if callable(method):

                return self._call_callable(
                    method,
                    history=history,
                    features=features,
                    candidate=candidate,
                )

        # -----------------------------------------------------
        # 模块级函数
        # -----------------------------------------------------

        if hasattr(
            adapter,
            "__dict__"
        ):

            for method_name in method_names:

                method = getattr(
                    adapter,
                    method_name,
                    None,
                )

                if callable(method):

                    return self._call_callable(
                        method,
                        history=history,
                        features=features,
                        candidate=candidate,
                    )

        raise FeatureAdapterError(
            "无法找到可执行的分析接口"
        )

    # =========================================================
    # 输出标准化
    # =========================================================

    @staticmethod
    def _normalize_output(
        result: Any,
    ) -> Dict[str, Any]:
        """
        将不同模型输出统一为 dict。
        """

        if result is None:

            return {}

        if isinstance(
            result,
            dict
        ):

            return dict(result)

        if isinstance(
            result,
            (list, tuple)
        ):

            return {
                "values": list(result)
            }

        return {
            "value": result
        }

    # =========================================================
    # 单个Adapter运行
    # =========================================================

    def run(
        self,
        name: str,
        *,
        history=None,
        features=None,
        candidate=None,
        raise_error: bool = True,
    ) -> Dict[str, Any]:
        """
        执行指定Adapter。
        """

        if name not in self._adapters:

            raise KeyError(
                f"未知Adapter: {name}"
            )

        config = self._adapters[name]

        if not config["enabled"]:

            return {
                "model_name": name,
                "version": config["version"],
                "features": {},
                "metadata": {
                    "enabled": False,
                    "skipped": True,
                },
            }

        try:

            result = self._execute(
                config["adapter"],
                history=history,
                features=features,
                candidate=candidate,
            )

            normalized = (
                self._normalize_output(
                    result
                )
            )

            return {
                "model_name": name,
                "version": config["version"],
                "features": normalized,
                "metadata": {
                    **config["metadata"],
                    "enabled": True,
                },
            }

        except Exception as exc:

            if raise_error:
                raise FeatureAdapterError(
                    f"Adapter [{name}] 执行失败: "
                    f"{exc}"
                ) from exc

            return {
                "model_name": name,
                "version": config["version"],
                "features": {},
                "metadata": {
                    **config["metadata"],
                    "enabled": True,
                    "error": str(exc),
                },
            }

    # =========================================================
    # 批量运行
    # =========================================================

    def run_all(
        self,
        *,
        history=None,
        features=None,
        candidate=None,
        enabled_only: bool = True,
        raise_error: bool = True,
    ) -> Dict[str, Dict[str, Any]]:
        """
        批量执行所有Adapter。
        """

        names = self.names(
            enabled_only=enabled_only
        )

        results = {}

        for name in names:

            results[name] = self.run(
                name,
                history=history,
                features=features,
                candidate=candidate,
                raise_error=raise_error,
            )

        return results

    # =========================================================
    # 注册默认分析模块
    # =========================================================

    def register_analysis_module(
        self,
        name: str,
        module_path: str,
        *,
        version: str = "1.0.0",
        enabled: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """
        注册 analysis 模块。

        注意：
        这里只负责加载和注册，
        不修改原 analysis 文件。
        """

        module = self.load_module(
            module_path
        )

        self.register(
            name,
            module,
            version=version,
            enabled=enabled,
            metadata={
                "module": module_path,
                **(metadata or {}),
            },
        )

        return module

    # =========================================================
    # 默认模型注册
    # =========================================================

    def register_default_models(
        self,
        *,
        strict: bool = False,
    ) -> Dict[str, bool]:
        """
        尝试注册当前项目已经存在的 analysis 模块。

        strict=False：
            某个模块不存在时跳过。

        strict=True：
            任一模块不存在立即抛出异常。

        这样可以兼容当前项目不同阶段的目录结构。
        """

        modules = {
            "hot_cold": "analysis.hot_cold",
            "omission": "analysis.omission",
            "frequency": "analysis.frequency",
            "interval": "analysis.interval",
            "distribution": "analysis.distribution",
            "sum": "analysis.sum_analysis",
            "consecutive": "analysis.consecutive",
        }

        result = {}

        for name, module_path in modules.items():

            try:

                self.register_analysis_module(
                    name,
                    module_path,
                    metadata={
                        "category":
                            "historical_analysis"
                    },
                )

                result[name] = True

            except (
                ImportError,
                ModuleNotFoundError,
            ):

                result[name] = False

                if strict:
                    raise

        return result

    # =========================================================
    # 汇总
    # =========================================================

    def merge_results(
        self,
        results: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        将多个Adapter结果合并成统一Feature集合。
        """

        merged = {}

        for name, result in results.items():

            merged[name] = (
                result.get(
                    "features",
                    {}
                )
            )

        return merged

    # =========================================================
    # 信息
    # =========================================================

    def info(self) -> Dict[str, Any]:

        return {
            "version": self.VERSION,
            "adapter_count":
                self.count(),
            "enabled_count":
                self.count(
                    enabled_only=True
                ),
            "adapters": self.names(),
        }