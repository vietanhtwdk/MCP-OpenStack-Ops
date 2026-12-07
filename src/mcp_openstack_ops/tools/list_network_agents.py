"""Tool implementation for list_network_agents."""

import json

from ..functions import list_network_agents as _list_network_agents
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def list_network_agents() -> str:
    """
    List Neutron network agents (L3, DHCP, metadata, OVS, etc.) across the
    cluster, with their host, type, and alive/admin-state status.

    Use when debugging networking issues at the agent level - e.g.
    confirming an L3 agent is alive on the host hosting a router.

    Returns:
        List of network agents in JSON format.
    """
    try:
        logger.info("Listing network agents")
        result = _list_network_agents()
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to list network agents - {e!s}"
        logger.error(error_msg)
        return error_msg
