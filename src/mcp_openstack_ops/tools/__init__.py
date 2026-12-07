"""Tool registration utilities for OpenStack MCP."""

import importlib
import logging
import os
import pkgutil
from collections.abc import Iterable

logger = logging.getLogger(__name__)

# The code-execution pair: with MCP_TOOL_MODE=code these are the ONLY tools
# registered, which keeps the schema loaded into every session tiny.
CODE_TOOL_MODULES = frozenset({'openstack_execute', 'openstack_search_functions'})


def _iter_tool_modules() -> Iterable[str]:
    """Yield importable tool module names within this package."""
    for module_info in pkgutil.iter_modules(__path__):  # type: ignore[name-defined]
        name = module_info.name
        if name.startswith('_'):
            continue
        yield name


def _tool_mode() -> str:
    """'full' (default: every tool plus the code pair) or 'code' (code pair only)."""
    mode = os.environ.get('MCP_TOOL_MODE', 'full').strip().lower()
    if mode not in ('full', 'code'):
        logger.warning(f"Unknown MCP_TOOL_MODE '{mode}', using 'full'")
        return 'full'
    return mode


def register_all_tools() -> None:
    """Import tool modules so decorators register with FastMCP."""
    mode = _tool_mode()
    for module_name in sorted(_iter_tool_modules()):
        if mode == 'code' and module_name not in CODE_TOOL_MODULES:
            continue
        importlib.import_module(f"{__name__}.{module_name}")
