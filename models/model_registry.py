"""
DLT-LAB V5.0
Model Registry

职责：
1. 统一注册模型
2. 统一获取模型
3. 管理模型启用/禁用状态
4. 管理模型版本
5. 管理模型优先级
6. 支持模型元数据
7. 支持批量注册
8. 为 Model Fusion / Score Engine 提供统一模型出口

架构：

FeaturePipeline
      ↓
FeatureAdapter
      ↓
Model Registry
      ↓
Model Fusion
      ↓
Final Scorer
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional


class ModelRegistryError(Exception):
    """Model Registry 基础异常。"""


class ModelNotFoundError(ModelRegistryError):
    """模型不存在。"""


class DuplicateModelError(ModelRegistryError):
    """模型重复注册。"""


class ModelRegistry:
    """
    DLT-LAB 模型注册中心。

    每个模型统一保存：

    {
        "name": "...",
        "model": object,
        "version": "...",
        "enabled": True,
        "priority": 0,
        "metadata": {...}
    }
    """

    VERSION = "1.0.0"

    def __init__(self):
        self._models: Dict[
            str,
            Dict[str, Any]
        ] = {}

    # =========================================================
    # 注册模型
    # =========================================================

    def register(
        self,
        name: str,
        model: Any,
        *,
        version: str = "1.0.0",
        enabled: bool = True,
        priority: int = 0,
        metadata: Optional[
            Dict[str, Any]
        ] = None,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        """
        注册模型。
        """

        if not name:
            raise ValueError(
                "模型名称不能为空"
            )

        if model is None:
            raise ValueError(
                "模型对象不能为空"
            )

        if (
            name in self._models
            and not overwrite
        ):
            raise DuplicateModelError(
                f"模型已存在: {name}"
            )

        record = {
            "name": name,
            "model": model,
            "version": version,
            "enabled": bool(enabled),
            "priority": int(priority),
            "metadata": dict(
                metadata or {}
            ),
        }

        self._models[name] = record

        return self._public_record(
            record
        )

    # =========================================================
    # 注销模型
    # =========================================================

    def unregister(
        self,
        name: str,
    ) -> bool:
        """
        删除模型。
        """

        if name not in self._models:
            return False

        del self._models[name]

        return True

    # =========================================================
    # 获取模型
    # =========================================================

    def get(
        self,
        name: str,
    ) -> Any:
        """
        获取模型对象。
        """

        if name not in self._models:
            raise ModelNotFoundError(
                f"模型不存在: {name}"
            )

        return self._models[name]["model"]

    # =========================================================
    # 获取完整记录
    # =========================================================

    def get_record(
        self,
        name: str,
    ) -> Dict[str, Any]:
        """
        获取模型完整注册信息。
        """

        if name not in self._models:
            raise ModelNotFoundError(
                f"模型不存在: {name}"
            )

        return self._public_record(
            self._models[name]
        )

    # =========================================================
    # 是否存在
    # =========================================================

    def exists(
        self,
        name: str,
    ) -> bool:

        return name in self._models

    # =========================================================
    # 启用
    # =========================================================

    def enable(
        self,
        name: str,
    ) -> None:

        self._require(
            name
        )

        self._models[name][
            "enabled"
        ] = True

    # =========================================================
    # 禁用
    # =========================================================

    def disable(
        self,
        name: str,
    ) -> None:

        self._require(
            name
        )

        self._models[name][
            "enabled"
        ] = False

    # =========================================================
    # 设置优先级
    # =========================================================

    def set_priority(
        self,
        name: str,
        priority: int,
    ) -> None:

        self._require(
            name
        )

        self._models[name][
            "priority"
        ] = int(priority)

    # =========================================================
    # 更新版本
    # =========================================================

    def set_version(
        self,
        name: str,
        version: str,
    ) -> None:

        self._require(
            name
        )

        if not version:
            raise ValueError(
                "模型版本不能为空"
            )

        self._models[name][
            "version"
        ] = version

    # =========================================================
    # 更新元数据
    # =========================================================

    def update_metadata(
        self,
        name: str,
        metadata: Dict[str, Any],
    ) -> None:

        self._require(
            name
        )

        if not isinstance(
            metadata,
            dict,
        ):
            raise TypeError(
                "metadata必须是dict"
            )

        self._models[name][
            "metadata"
        ].update(
            metadata
        )

    # =========================================================
    # 模型列表
    # =========================================================

    def list_models(
        self,
        *,
        enabled_only: bool = False,
        sort_by_priority: bool = False,
    ) -> List[str]:

        names = []

        for name, record in (
            self._models.items()
        ):

            if (
                enabled_only
                and not record["enabled"]
            ):
                continue

            names.append(
                name
            )

        if sort_by_priority:

            names.sort(
                key=lambda item:
                    self._models[item][
                        "priority"
                    ],
                reverse=True,
            )

        return names

    # =========================================================
    # 模型记录
    # =========================================================

    def list_records(
        self,
        *,
        enabled_only: bool = False,
        sort_by_priority: bool = False,
    ) -> List[Dict[str, Any]]:

        names = self.list_models(
            enabled_only=enabled_only,
            sort_by_priority=sort_by_priority,
        )

        return [
            self.get_record(name)
            for name in names
        ]

    # =========================================================
    # 数量
    # =========================================================

    def count(
        self,
        *,
        enabled_only: bool = False,
    ) -> int:

        return len(
            self.list_models(
                enabled_only=enabled_only
            )
        )

    # =========================================================
    # 批量注册
    # =========================================================

    def register_many(
        self,
        models: Iterable,
        *,
        overwrite: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        批量注册。

        支持：

        [
            {
                "name": "...",
                "model": ...,
                "version": "...",
                "enabled": True,
                "priority": 10,
                "metadata": {...},
            }
        ]
        """

        results = []

        for item in models:

            if not isinstance(
                item,
                dict,
            ):
                raise TypeError(
                    "批量注册项目必须是dict"
                )

            if "name" not in item:
                raise ValueError(
                    "批量注册缺少name"
                )

            if "model" not in item:
                raise ValueError(
                    "批量注册缺少model"
                )

            results.append(
                self.register(
                    item["name"],
                    item["model"],
                    version=item.get(
                        "version",
                        "1.0.0",
                    ),
                    enabled=item.get(
                        "enabled",
                        True,
                    ),
                    priority=item.get(
                        "priority",
                        0,
                    ),
                    metadata=item.get(
                        "metadata"
                    ),
                    overwrite=overwrite,
                )
            )

        return results

    # =========================================================
    # 获取启用模型对象
    # =========================================================

    def get_enabled_models(
        self,
        *,
        sort_by_priority: bool = True,
    ) -> Dict[str, Any]:

        names = self.list_models(
            enabled_only=True,
            sort_by_priority=sort_by_priority,
        )

        return {
            name: self._models[name][
                "model"
            ]
            for name in names
        }

    # =========================================================
    # 获取全部模型对象
    # =========================================================

    def get_all_models(self) -> Dict[
        str,
        Any
    ]:

        return {
            name: record["model"]
            for name, record
            in self._models.items()
        }

    # =========================================================
    # 检查模型
    # =========================================================

    def validate_model(
        self,
        name: str,
    ) -> bool:
        """
        基础模型合法性检查。

        允许：

        callable
        或具有常见执行方法的对象
        """

        model = self.get(
            name
        )

        if callable(model):
            return True

        methods = [
            "predict",
            "score",
            "analyze",
            "run",
            "calculate",
            "extract",
            "transform",
        ]

        return any(
            callable(
                getattr(
                    model,
                    method,
                    None,
                )
            )
            for method in methods
        )

    # =========================================================
    # 批量检查
    # =========================================================

    def validate_all(
        self,
        *,
        enabled_only: bool = False,
    ) -> Dict[str, bool]:

        names = self.list_models(
            enabled_only=enabled_only
        )

        return {
            name: self.validate_model(
                name
            )
            for name in names
        }

    # =========================================================
    # 信息
    # =========================================================

    def info(self) -> Dict[str, Any]:

        return {
            "version": self.VERSION,
            "model_count": self.count(),
            "enabled_count": self.count(
                enabled_only=True
            ),
            "models": self.list_models(),
            "enabled_models":
                self.list_models(
                    enabled_only=True
                ),
        }

    # =========================================================
    # 清空
    # =========================================================

    def clear(self) -> None:
        """
        清空注册中心。

        主要用于测试。
        """

        self._models.clear()

    # =========================================================
    # 内部方法
    # =========================================================

    def _require(
        self,
        name: str,
    ) -> None:

        if name not in self._models:
            raise ModelNotFoundError(
                f"模型不存在: {name}"
            )

    @staticmethod
    def _public_record(
        record: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        对外返回记录。

        注意：
        model对象本身保留，
        方便内部使用。
        """

        return {
            "name": record["name"],
            "model": record["model"],
            "version": record["version"],
            "enabled": record["enabled"],
            "priority": record["priority"],
            "metadata": dict(
                record["metadata"]
            ),
        }