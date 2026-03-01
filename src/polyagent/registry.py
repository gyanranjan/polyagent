from __future__ import annotations

import importlib
import importlib.util
import pkgutil
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import cast

from polyagent.runtime.payloads import Envelope
from polyagent.runtime.toolbox import Toolbox

HandleFn = Callable[[Envelope, Toolbox], Envelope]


def _load_builtin_module(agent_name: str) -> ModuleType | None:
    try:
        return importlib.import_module(f"polyagent.agents.{agent_name}.agent")
    except ModuleNotFoundError:
        return None


def _load_filesystem_module(agent_name: str, base_dir: Path | None = None) -> ModuleType | None:
    root = (base_dir or Path.cwd()) / "agents" / agent_name / "agent.py"
    if not root.exists():
        return None

    spec = importlib.util.spec_from_file_location(f"polyagent_fs_{agent_name}", root)
    if not spec or not spec.loader:
        return None

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_agent(agent_name: str) -> HandleFn:
    module = _load_builtin_module(agent_name) or _load_filesystem_module(agent_name)
    if module is None:
        raise ValueError(f"Agent not found: {agent_name}")

    handle = getattr(module, "handle", None)
    if not callable(handle):
        raise TypeError(f"Agent '{agent_name}' missing callable handle(envelope, toolbox)")
    return cast(HandleFn, handle)


def list_agents() -> list[str]:
    names: set[str] = set()

    import polyagent.agents as builtins_pkg

    for item in pkgutil.iter_modules(builtins_pkg.__path__):
        if item.ispkg:
            names.add(item.name)

    fs_agents_root = Path.cwd() / "agents"
    if fs_agents_root.exists():
        for child in fs_agents_root.iterdir():
            if child.is_dir() and (child / "agent.py").exists():
                names.add(child.name)

    return sorted(names)
