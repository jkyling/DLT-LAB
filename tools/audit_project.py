from __future__ import annotations

import ast
import re
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent

EXCLUDED_DIRS = {
    "venv",
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".idea",
    ".vscode",
}


def is_excluded(path: Path) -> bool:
    return any(part in EXCLUDED_DIRS for part in path.parts)


def get_python_files() -> list[Path]:
    files = []
    for path in ROOT.rglob("*.py"):
        if not is_excluded(path):
            files.append(path)
    return sorted(files)


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def extract_imports(path: Path) -> list[str]:
    imports: list[str] = []

    try:
        source = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        try:
            source = path.read_text(encoding="utf-8-sig")
        except Exception:
            return imports
    except Exception:
        return imports

    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError:
        return ["<SYNTAX_ERROR>"]
    except Exception:
        return ["<PARSE_ERROR>"]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                imports.append(item.name)

        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""

            if node.level:
                prefix = "." * node.level
                imports.append(prefix + module)
            else:
                imports.append(module)

    return sorted(set(imports))


def versioned_filename(name: str) -> bool:
    patterns = [
        r"_v\d+(?:[._-]\d+)*",
        r"_version\d+",
        r"_old",
        r"_new",
        r"_bak",
        r"_copy",
        r"_test",
    ]

    stem = Path(name).stem.lower()

    return any(re.search(pattern, stem) for pattern in patterns)


def collect_duplicate_basenames(files: list[Path]):
    groups: dict[str, list[Path]] = defaultdict(list)

    for path in files:
        groups[path.name.lower()].append(path)

    return {
        name: paths
        for name, paths in groups.items()
        if len(paths) > 1
    }


def collect_import_graph(files: list[Path]):
    graph = {}

    for path in files:
        graph[relative(path)] = extract_imports(path)

    return graph


def collect_data_files():
    extensions = {
        ".db",
        ".sqlite",
        ".sqlite3",
        ".csv",
        ".xlsx",
        ".xls",
        ".json",
    }

    results = []

    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue

        if is_excluded(path):
            continue

        if path.suffix.lower() in extensions:
            results.append(path)

    return sorted(results)


def print_header(title: str):
    print()
    print("=" * 80)
    print(title)
    print("=" * 80)


def main():
    python_files = get_python_files()

    print_header("DLT-LAB PROJECT AUDIT")
    print(f"Project root: {ROOT}")
    print(f"Python files : {len(python_files)}")

    # ---------------------------------------------------------
    # 1. Python file inventory
    # ---------------------------------------------------------
    print_header("1. PYTHON FILES")

    for path in python_files:
        print(relative(path))

    # ---------------------------------------------------------
    # 2. Versioned / suspicious filenames
    # ---------------------------------------------------------
    print_header("2. VERSIONED / SUSPICIOUS FILE NAMES")

    suspicious = [
        path
        for path in python_files
        if versioned_filename(path.name)
    ]

    if suspicious:
        for path in suspicious:
            print(relative(path))
    else:
        print("None found.")

    # ---------------------------------------------------------
    # 3. Duplicate basenames
    # ---------------------------------------------------------
    print_header("3. DUPLICATE FILE NAMES")

    duplicates = collect_duplicate_basenames(python_files)

    if duplicates:
        for name, paths in sorted(duplicates.items()):
            print(f"\n{name}")
            for path in paths:
                print(f"    {relative(path)}")
    else:
        print("None found.")

    # ---------------------------------------------------------
    # 4. Import graph
    # ---------------------------------------------------------
    print_header("4. IMPORT GRAPH")

    graph = collect_import_graph(python_files)

    for file_name, imports in graph.items():
        if not imports:
            continue

        print(f"\n[{file_name}]")

        for item in imports:
            print(f"    -> {item}")

    # ---------------------------------------------------------
    # 5. Data / database files
    # ---------------------------------------------------------
    print_header("5. DATA / DATABASE FILES")

    data_files = collect_data_files()

    if data_files:
        for path in data_files:
            try:
                size = path.stat().st_size
            except OSError:
                size = -1

            print(f"{relative(path)}    [{size} bytes]")
    else:
        print("None found.")

    # ---------------------------------------------------------
    # 6. Root directory files
    # ---------------------------------------------------------
    print_header("6. ROOT FILES")

    root_files = sorted(
        path for path in ROOT.iterdir()
        if path.is_file()
    )

    for path in root_files:
        print(path.name)

    # ---------------------------------------------------------
    # 7. Directory statistics
    # ---------------------------------------------------------
    print_header("7. DIRECTORY STATISTICS")

    dir_counts = defaultdict(int)

    for path in python_files:
        try:
            first_dir = path.relative_to(ROOT).parts[0]
        except Exception:
            continue

        dir_counts[first_dir] += 1

    for directory, count in sorted(
        dir_counts.items(),
        key=lambda x: (-x[1], x[0]),
    ):
        print(f"{directory:25s} {count:4d} Python files")

    print()
    print("=" * 80)
    print("AUDIT COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()