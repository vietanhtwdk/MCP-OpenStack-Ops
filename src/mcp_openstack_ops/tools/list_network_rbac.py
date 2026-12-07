"""Tool implementation for list_network_rbac."""

import json

from ..functions import list_network_rbac as _list_network_rbac
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def list_network_rbac(network_id: str | None = None) -> str:
    """
    List Neutron RBAC policies for networks, admin-scoped across all
    projects, showing which projects a network has been explicitly shared
    with beyond its own owning project.

    Functions:
    - See every project a network is shared to (or "*" for shared with
      everyone), with both owner and target project names resolved
    - Optionally filter to a single network's sharing policies

    Use when debugging access to a shared network - e.g. confirming whether
    a project that's using a network actually has an RBAC grant for it, or
    whether the sharing is project-specific vs. cluster-wide.

    Args:
        network_id: Network ID to filter by (optional - shows all network
            RBAC policies if omitted)

    Returns:
        List of RBAC policies in JSON format.
    """
    try:
        logger.info(f"Listing network RBAC policies (network_id={network_id})")
        result = _list_network_rbac(network_id=network_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)

    except Exception as e:
        error_msg = f"Error: Failed to list network RBAC policies - {e!s}"
        logger.error(error_msg)
        return error_msg
