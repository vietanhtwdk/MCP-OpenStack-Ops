"""Tool implementation for openstack_search_functions."""

import json

from ..code_exec.catalog import search_functions
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def openstack_search_functions(query: str = "") -> str:
    """
    Find functions callable from openstack_execute (read-only OpenStack,
    Magnum and CAPI queries). Keyword -> names+signatures; exact name -> full
    docs; empty -> all names.
    """
    try:
        logger.info(f"Searching functions: {query!r}")
        return json.dumps(search_functions(query), separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        logger.error(f"Function search failed: {e}")
        return f"Error: function search failed - {e!s}"
