"""
DLT-LAB V5.0
Project Snapshot Export Tool

功能:
1. 导出项目目录结构
2. 导出核心Python源码
3. 分析类和函数
4. 分析import依赖

输出:
project_snapshot.txt

用于:
- 架构检查
- 代码审查
- 模块接口同步
- 后续升级重构
"""


import os
import ast
from pathlib import Path
from datetime import datetime


# ==========================================================
# 项目根目录
# ==========================================================

ROOT_DIR = Path(__file__).resolve().parent.parent


OUTPUT_FILE = (
    ROOT_DIR /
    "project_snapshot.txt"
)


# ==========================================================
# 排除目录
# ==========================================================

EXCLUDE_DIRS = {

    ".git",

    ".idea",

    "__pycache__",

    ".pytest_cache",

    "venv",

    ".venv",

    "env",

    "node_modules",

    "database",

}


# ==========================================================
# 重点目录
# ==========================================================

CORE_DIRS = {

    "analysis",

    "feature",

    "models",

    "score_engine",

    "recommend",

    "learning",

    "adaptive",

    "performance",

    "probability",

    "crawler",

    "tools",

}


# ==========================================================
# Python文件分析
# ==========================================================


def analyze_python_file(
    filepath
):

    result = {

        "imports": [],

        "classes": [],

        "functions": [],

    }


    try:

        content = filepath.read_text(
            encoding="utf-8"
        )


        tree = ast.parse(
            content
        )


        for node in ast.walk(tree):


            # import

            if isinstance(
                node,
                ast.Import
            ):

                for name in node.names:

                    result["imports"].append(
                        name.name
                    )


            elif isinstance(
                node,
                ast.ImportFrom
            ):

                module = (
                    node.module
                    or ""
                )

                result["imports"].append(
                    module
                )


            # class

            elif isinstance(
                node,
                ast.ClassDef
            ):

                result["classes"].append(
                    node.name
                )


            # function

            elif isinstance(
                node,
                ast.FunctionDef
            ):

                result["functions"].append(
                    node.name
                )


    except Exception as e:


        result["error"] = str(e)


    return result



# ==========================================================
# 判断是否需要导出
# ==========================================================


def should_export_python(
    path
):


    parts = path.parts


    for part in parts:

        if part in EXCLUDE_DIRS:

            return False


    return (
        path.suffix
        ==
        ".py"
    )



# ==========================================================
# 目录树
# ==========================================================


def export_tree(
    root
):


    lines = []

    lines.append(
        "=" * 80
    )

    lines.append(
        "DLT-LAB V5.0 PROJECT TREE"
    )

    lines.append(
        "=" * 80
    )


    for current, dirs, files in os.walk(
        root
    ):


        dirs[:] = [
            d
            for d in dirs
            if d not in EXCLUDE_DIRS
        ]


        level = (
            Path(current)
            .relative_to(root)
            .parts
        )


        indent = (
            "    "
            *
            len(level)
        )


        folder = (
            Path(current)
            .name
        )


        if current != str(root):

            lines.append(
                f"{indent}📁 {folder}"
            )


        for file in files:


            if file.endswith(
                ".py"
            ):

                lines.append(
                    f"{indent}    📄 {file}"
                )


    return lines



# ==========================================================
# 获取核心文件
# ==========================================================


def get_python_files():

    files = []


    for current, dirs, filenames in os.walk(
        ROOT_DIR
    ):


        dirs[:] = [
            d
            for d in dirs
            if d not in EXCLUDE_DIRS
        ]


        for filename in filenames:


            path = (
                Path(current)
                /
                filename
            )


            if should_export_python(
                path
            ):

                files.append(
                    path
                )


    return files



# ==========================================================
# 输出源码
# ==========================================================


def export_code(
    filepath
):


    lines = []


    relative = filepath.relative_to(
        ROOT_DIR
    )


    lines.append(
        "\n\n"
        +
        "#" * 80
    )


    lines.append(
        f"# FILE: {relative}"
    )


    lines.append(
        "#" * 80
    )


    analysis = analyze_python_file(
        filepath
    )


    lines.append(
        "\n[IMPORTS]"
    )


    for item in analysis.get(
        "imports",
        []
    ):

        lines.append(
            f"- {item}"
        )


    lines.append(
        "\n[CLASSES]"
    )


    for item in analysis.get(
        "classes",
        []
    ):

        lines.append(
            f"- {item}"
        )


    lines.append(
        "\n[FUNCTIONS]"
    )


    for item in analysis.get(
        "functions",
        []
    ):

        lines.append(
            f"- {item}"
        )


    lines.append(
        "\n[SOURCE CODE]"
    )


    try:

        code = filepath.read_text(
            encoding="utf-8"
        )


        lines.append(
            code
        )


    except Exception as e:


        lines.append(
            f"读取失败: {e}"
        )


    return lines



# ==========================================================
# 主程序
# ==========================================================


def main():


    print(
        "=" * 70
    )


    print(
        "DLT-LAB V5.0"
    )


    print(
        "Project Snapshot Export"
    )


    print(
        "=" * 70
    )


    output = []


    output.append(
        "DLT-LAB V5.0 PROJECT SNAPSHOT"
    )


    output.append(
        f"生成时间: {datetime.now()}"
    )


    output.extend(
        export_tree(
            ROOT_DIR
        )
    )


    python_files = get_python_files()


    output.append(
        "\n\n"
        +
        "=" * 80
    )


    output.append(
        f"PYTHON FILE COUNT: {len(python_files)}"
    )


    output.append(
        "=" * 80
    )


    for file in sorted(
        python_files
    ):


        output.extend(
            export_code(
                file
            )
        )


    OUTPUT_FILE.write_text(
        "\n".join(output),
        encoding="utf-8"
    )


    print()

    print(
        "✅ 项目快照生成完成"
    )


    print(
        f"文件位置:"
    )


    print(
        OUTPUT_FILE
    )


    print(
        f"导出Python文件数量: {len(python_files)}"
    )


    print(
        "=" * 70
    )



if __name__ == "__main__":

    main()