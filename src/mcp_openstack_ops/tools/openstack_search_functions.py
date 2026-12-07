"""Tool implementation for openstack_search_functions (code mode)."""

import json

from ..code_exec.catalog import search_functions
from ..mcp_main import READ_ONLY_TOOL, mcp


@mcp.tool(annotations=READ_ONLY_TOOL)
async def openstack_search_functions(query: str = "") -> str:
    """Find the functions openstack_execute can call.

    Args:
        query: A keyword (names and signatures that match), an exact function
            name (full documentation and signature), or empty (every name)

    Returns:
        JSON string with the matches, the documentation, or the name list.
    """
    return json.dumps(search_functions(query), separators=(",", ":"), ensure_ascii=False, default=str)
