"""
DLT-LAB V5.2
Model Registry
模型注册中心

职责：
1. 统一管理所有模型
2. 管理模型基本信息
3. 管理模型状态
4. 管理模型权重
5. 为 Model Fusion Engine 提供模型列表
6. 为未来 Learning / Adaptive Weight 提供扩展接口

注意：
Registry 不负责模型预测。
Registry 不负责模型计算。
"""

from copy import deepcopy
from datetime import datetime


class ModelRegistry:
    """DLT-LAB 模型注册中心"""

    VALID_STATUS = {
        "experimental",
        "testing",
        "production",
        "deprecated",
        "disabled",
    }

    VALID_CATEGORY = {
        "statistical",
        "probability",
        "simulation",
        "ensemble",
        "ai",
        "other",
    }

    def __init__(self):
        self._models = {}

        # 初始化系统内置模型
        self._register_builtin_models()

    # ============================================================
    # 内置模型
    # ============================================================

    def _register_builtin_models(self):
        """注册 DLT-LAB 当前已有模型"""

        builtin_models = [
            {
                "id": "M001",
                "name": "hot",
                "version": "1.0.0",
                "category": "statistical",
                "weight": 1.0,
                "status": "production",
                "description": "冷热号模型",
            },
            {
                "id": "M002",
                "name": "omission",
                "version": "1.0.0",
                "category": "statistical",
                "weight": 1.0,
                "status": "production",
                "description": "遗漏模型",
            },
            {
                "id": "M003",
                "name": "trend",
                "version": "1.0.0",
                "category": "statistical",
                "weight": 1.0,
                "status": "production",
                "description": "趋势模型",
            },
            {
                "id": "M004",
                "name": "interval",
                "version": "1.0.0",
                "category": "statistical",
                "weight": 1.0,
                "status": "production",
                "description": "区间模型",
            },
            {
                "id": "M005",
                "name": "sum",
                "version": "1.0.0",
                "category": "statistical",
                "weight": 1.0,
                "status": "production",
                "description": "和值模型",
            },
            {
                "id": "M006",
                "name": "consecutive",
                "version": "1.0.0",
                "category": "statistical",
                "weight": 1.0,
                "status": "production",
                "description": "连号模型",
            },
            {
                "id": "M007",
                "name": "frequency",
                "version": "1.0.0",
                "category": "statistical",
                "weight": 1.0,
                "status": "production",
                "description": "频率模型",
            },
            {
                "id": "M008",
                "name": "distribution",
                "version": "1.0.0",
                "category": "statistical",
                "weight": 1.0,
                "status": "production",
                "description": "分布模型",
            },
            {
                "id": "M009",
                "name": "random",
                "version": "1.0.0",
                "category": "simulation",
                "weight": 1.0,
                "status": "production",
                "description": "随机基准模型",
            },
            {
                "id": "M010",
                "name": "bayesian",
                "version": "1.0.0",
                "category": "probability",
                "weight": 1.0,
                "status": "production",
                "description": "贝叶斯概率模型",
            },
            {
                "id": "M011",
                "name": "monte_carlo",
                "version": "1.0.0",
                "category": "simulation",
                "weight": 1.0,
                "status": "production",
                "description": "蒙特卡洛模拟模型",
            },
            {
                "id": "M012",
                "name": "combination",
                "version": "1.0.0",
                "category": "probability",
                "weight": 1.0,
                "status": "production",
                "description": "组合概率模型",
            },
            {
                "id": "M013",
                "name": "ensemble",
                "version": "1.0.0",
                "category": "ensemble",
                "weight": 1.0,
                "status": "production",
                "description": "集成模型",
            },
        ]

        for model in builtin_models:
            self.register(model)

    # ============================================================
    # 注册
    # ============================================================

    def register(self, model_info):
        """
        注册模型

        参数：
            model_info: dict

        返回：
            dict
        """

        if not isinstance(model_info, dict):
            raise TypeError("model_info 必须是 dict")

        if "name" not in model_info:
            raise ValueError("模型必须包含 name")

        name = str(model_info["name"]).strip().lower()

        if not name:
            raise ValueError("模型名称不能为空")

        model_id = model_info.get("id")

        if not model_id:
            model_id = f"M{len(self._models) + 1:03d}"

        status = model_info.get("status", "experimental")

        if status not in self.VALID_STATUS:
            raise ValueError(
                f"无效模型状态: {status}"
            )

        category = model_info.get("category", "other")

        if category not in self.VALID_CATEGORY:
            category = "other"

        try:
            weight = float(model_info.get("weight", 1.0))
        except (TypeError, ValueError):
            weight = 1.0

        if weight < 0:
            weight = 0.0

        now = datetime.now().isoformat(timespec="seconds")

        record = {
            "id": str(model_id),
            "name": name,
            "version": str(model_info.get("version", "1.0.0")),
            "category": category,
            "weight": weight,
            "status": status,
            "enabled": model_info.get(
                "enabled",
                status not in {"deprecated", "disabled"}
            ),
            "description": model_info.get(
                "description",
                ""
            ),
            "performance": deepcopy(
                model_info.get("performance", {})
            ),
            "input_features": deepcopy(
                model_info.get("input_features", [])
            ),
            "output_type": model_info.get(
                "output_type",
                "score"
            ),
            "created_at": model_info.get(
                "created_at",
                now
            ),
            "updated_at": now,
        }

        self._models[name] = record

        return deepcopy(record)

    # ============================================================
    # 注销
    # ============================================================

    def unregister(self, name):
        """删除模型注册信息"""

        name = str(name).strip().lower()

        if name not in self._models:
            return False

        del self._models[name]

        return True

    # ============================================================
    # 查询
    # ============================================================

    def get(self, name):
        """获取指定模型"""

        if name is None:
            return None

        name = str(name).strip().lower()

        model = self._models.get(name)

        if model is None:
            return None

        return deepcopy(model)

    def get_model(self, name):
        """get 的兼容接口"""

        return self.get(name)

    # ============================================================
    # 获取全部模型
    # ============================================================

    def all(self):
        """获取全部模型"""

        return deepcopy(
            list(self._models.values())
        )

    def list_models(self):
        """兼容接口"""

        return self.all()

    # ============================================================
    # 获取启用模型
    # ============================================================

    def get_enabled_models(self):
        """获取当前启用模型"""

        return [
            deepcopy(model)
            for model in self._models.values()
            if model.get("enabled", True)
            and model.get("status") not in {
                "deprecated",
                "disabled",
            }
        ]

    # ============================================================
    # 获取正式模型
    # ============================================================

    def get_production_models(self):
        """获取正式生产模型"""

        return [
            deepcopy(model)
            for model in self._models.values()
            if model.get("status") == "production"
            and model.get("enabled", True)
        ]

    # ============================================================
    # 修改权重
    # ============================================================

    def update_weight(self, name, weight):
        """修改模型权重"""

        name = str(name).strip().lower()

        if name not in self._models:
            raise KeyError(
                f"模型不存在: {name}"
            )

        try:
            weight = float(weight)
        except (TypeError, ValueError):
            raise ValueError(
                "weight 必须是数字"
            )

        if weight < 0:
            raise ValueError(
                "weight 不能小于0"
            )

        self._models[name]["weight"] = weight
        self._models[name]["updated_at"] = (
            datetime.now().isoformat(timespec="seconds")
        )

        return self.get(name)

    # ============================================================
    # 修改状态
    # ============================================================

    def update_status(self, name, status):
        """修改模型状态"""

        name = str(name).strip().lower()

        if name not in self._models:
            raise KeyError(
                f"模型不存在: {name}"
            )

        if status not in self.VALID_STATUS:
            raise ValueError(
                f"无效状态: {status}"
            )

        self._models[name]["status"] = status

        self._models[name]["enabled"] = (
            status not in {
                "deprecated",
                "disabled",
            }
        )

        self._models[name]["updated_at"] = (
            datetime.now().isoformat(timespec="seconds")
        )

        return self.get(name)

    # ============================================================
    # 更新模型表现
    # ============================================================

    def update_performance(
        self,
        name,
        performance
    ):
        """更新模型历史表现"""

        name = str(name).strip().lower()

        if name not in self._models:
            raise KeyError(
                f"模型不存在: {name}"
            )

        if not isinstance(performance, dict):
            raise TypeError(
                "performance 必须是 dict"
            )

        self._models[name]["performance"] = (
            deepcopy(performance)
        )

        self._models[name]["updated_at"] = (
            datetime.now().isoformat(timespec="seconds")
        )

        return self.get(name)

    # ============================================================
    # 统计
    # ============================================================

    def count(self):
        """模型总数"""

        return len(self._models)

    def enabled_count(self):
        """启用模型数量"""

        return len(self.get_enabled_models())

    # ============================================================
    # 导出
    # ============================================================

    def export(self):
        """导出整个 Registry"""

        return {
            "total_models": self.count(),
            "enabled_models": self.enabled_count(),
            "models": self.all(),
        }


# ================================================================
# 默认 Registry
# ================================================================

default_registry = ModelRegistry()