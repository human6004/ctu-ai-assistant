"""Static Python import checks for ADR-0004 and CODEBASE_DESIGN §2."""

import ast
from collections.abc import Iterator
from graphlib import TopologicalSorter
from importlib.util import resolve_name
from pathlib import Path

import pytest

BUSINESS = {"ai", "backend", "builder"}
ENTRYPOINTS = {"api", "bootstrap", "worker"}
FORBIDDEN = {
    "api": {"worker", "builder"},
    "bootstrap": {"worker", "builder", "ai"},
    "worker": {"api", "bootstrap", "ai", "backend", "fastapi"},
    "builder": ENTRYPOINTS | {"ai", "backend", "fastapi"},
    "ai": ENTRYPOINTS | {"backend", "builder"},
    "backend": ENTRYPOINTS
    | {
        "builder",
        "graph",
        "neo4j",
        "langgraph",
        "langchain_core",
        "langchain",
        "openai",
        "ollama",
        "anthropic",
        "vllm",
    },
}


def imports(path: Path, package: str) -> Iterator[str]:
    for node in ast.walk(ast.parse(path.read_bytes(), filename=str(path))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            for alias in node.names:
                yield f"{base}.{alias.name}"


def check_imports(root: Path) -> None:
    graph: dict[str, set[str]] = {}
    for path in root.rglob("*.py"):
        parts = path.relative_to(root).with_suffix("").parts
        package = ".".join(("ctu_assistant", *parts[:-1]))
        module = f"{package}.{parts[-1]}".removesuffix(".__init__")
        graph[module] = {name.removeprefix("src.") for name in imports(path, package)}
    assert graph, f"No Python modules in {root}"

    # Importing a symbol loads its module and any enclosing package initializers.
    dependencies = {module: edges.copy() for module, edges in graph.items()}
    for module, edges in graph.items():
        for name in edges:
            parent = name.rpartition(".")[0]
            # A symbol on the current package needs its initializer, unlike a sibling.
            if name not in graph and parent in graph:
                dependencies[module].add(parent)
            while parent and not module.startswith(parent + ".") and parent != module:
                if parent in graph:
                    dependencies[module].add(parent)
                parent = parent.rpartition(".")[0]

    for module in TopologicalSorter(dependencies).static_order():
        if module not in graph:
            continue
        caller = module.removeprefix("ctu_assistant.").split(".")[0]
        blocked = FORBIDDEN.get(caller, ENTRYPOINTS | BUSINESS)
        direct = graph[module].copy()
        for dependency in dependencies[module]:
            graph[module].update(graph.get(dependency, ()))
        for target in sorted(graph[module], key=lambda name: (name not in direct, name)):
            name = target.removeprefix("ctu_assistant.")
            group = name.split(".")[0]
            internal_ai = (
                caller == "backend"
                and group == "ai"
                and not (name == "ai.public" or name.startswith("ai.public."))
            )
            assert not (internal_ai or group in blocked or group == "tests"), (
                f"forbidden import: {module} -> {target}"
            )


def test_application_imports() -> None:
    check_imports(Path("src/ctu_assistant"))


def test_public_interface_is_allowed_in_regular_packages(tmp_path: Path) -> None:
    (tmp_path / "ai").mkdir()
    (tmp_path / "ai/__init__.py").write_text('"""AI package."""')
    (tmp_path / "ai/public.py").write_text("class Run: pass")
    (tmp_path / "backend.py").write_text("from .ai.public import Run")
    check_imports(tmp_path)


@pytest.mark.parametrize(
    ("module", "statement"),
    [
        ("backend/messages", "from ..ai import runtime as engine"),
        ("backend/messages", "import src.ctu_assistant.ai.runtime"),
        ("backend/messages", "import neo4j as driver"),
        ("backend/messages", "from ctu_assistant.builder import writer"),
        ("backend/messages", "from langgraph.graph import StateGraph"),
        ("backend/messages", "from langchain_core.language_models import BaseChatModel"),
        ("ai/runtime", "from ctu_assistant import backend"),
        ("worker", "from .api import create_app"),
        ("builder/writer", "import fastapi"),
        ("models/ports", "from ..backend import identity"),
        ("registry", "from tests import fakes"),
        ("api", "from . import worker"),
    ],
)
def test_reverse_dependency(tmp_path: Path, module: str, statement: str) -> None:
    source = tmp_path / f"{module}.py"
    source.parent.mkdir(exist_ok=True)
    source.write_text(statement, encoding="utf-8")
    with pytest.raises(AssertionError, match="forbidden"):
        check_imports(tmp_path)


def test_cycle_through_relative_imports(tmp_path: Path) -> None:
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend/a.py").write_text("from . import b as store")
    (tmp_path / "backend/b.py").write_text("from ctu_assistant.backend.a import load")
    with pytest.raises(ValueError, match="cycle"):
        check_imports(tmp_path)


def test_backend_cannot_reach_driver_via_shared_module(tmp_path: Path) -> None:
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend/a.py").write_text("from ..registry import lookup")
    (tmp_path / "registry.py").write_text("from neo4j import Driver")
    with pytest.raises(AssertionError, match="forbidden"):
        check_imports(tmp_path)


def test_worker_loads_package_init_before_submodule(tmp_path: Path) -> None:
    (tmp_path / "worker.py").write_text("from .registry.jobs import claim")
    (tmp_path / "registry").mkdir()
    (tmp_path / "registry/__init__.py").write_text("import fastapi")
    (tmp_path / "registry/jobs.py").write_text("def claim(): pass")
    with pytest.raises(AssertionError, match="forbidden"):
        check_imports(tmp_path)


def test_cycle_via_package_init(tmp_path: Path) -> None:
    (tmp_path / "registry.py").write_text("from .files.reader import read")
    (tmp_path / "files").mkdir()
    (tmp_path / "files/__init__.py").write_text("from ..registry import lookup")
    (tmp_path / "files/reader.py").write_text("def read(): pass")
    with pytest.raises(ValueError, match="cycle"):
        check_imports(tmp_path)


def test_package_symbol_can_close_a_cycle_but_sibling_does_not(tmp_path: Path) -> None:
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "__init__.py").write_text("from .messages import send\nRATE = 1")
    (backend / "limits.py").write_text("RATE = 1")
    messages = backend / "messages.py"
    messages.write_text("from . import limits\ndef send(): return limits.RATE")
    check_imports(tmp_path)
    messages.write_text("from . import RATE\ndef send(): return RATE")
    with pytest.raises(ValueError, match="cycle"):
        check_imports(tmp_path)
