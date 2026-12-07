"""Tool registration utilities for OpenStack MCP."""

import asyncio
import importlib
import pkgutil
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor

from .. import settings

# Registered only in code mode (MCP_TOOL_MODE=code).
CODE_TOOL_MODULES = frozenset({'openstack_execute', 'openstack_search_functions'})


def _iter_tool_modules() -> Iterable[str]:
    """Yield importable tool module names within this package."""
    for module_info in pkgutil.iter_modules(__path__):  # type: ignore[name-defined]
        name = module_info.name
        if name.startswith('_'):
            continue
        yield name

def register_all_tools() -> None:
    """Import every tool module so decorators register with FastMCP.

    In code mode every tool module is imported too, so the sandbox can reach
    the read-only tools, but only the two code tools stay visible to clients.
    In the default mode the code tools are not registered at all.
    """
    code_mode = settings.tool_mode() == 'code'
    for module_name in sorted(_iter_tool_modules()):
        if module_name in CODE_TOOL_MODULES and not code_mode:
            continue
        importlib.import_module(f"{__name__}.{module_name}")
    if code_mode:
        _hide_tools_behind_code_mode()


def _hide_tools_behind_code_mode() -> None:
    from ..code_exec.catalog import capture_read_tools
    from ..mcp_main import mcp

    # list_tools is async and this runs at import time, possibly inside a
    # running loop, so read it from a short-lived thread with its own loop.
    with ThreadPoolExecutor(max_workers=1) as pool:
        tools = pool.submit(asyncio.run, mcp.list_tools()).result()
    capture_read_tools(tools)
    mcp.disable(names={tool.name for tool in tools if tool.name not in CODE_TOOL_MODULES})
