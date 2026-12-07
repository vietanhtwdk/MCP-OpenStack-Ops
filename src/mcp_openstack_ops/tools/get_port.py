"""Tool implementation for get_port."""

import json

from ..functions import get_port as _get_port
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_port(port_id: str) -> str:
    """
    Get a single Neutron port by ID, admin-scoped across all projects.

    Functions:
    - Look up a port's network, fixed IPs, MAC address, device binding
    - Show which project owns the port and which host/vif type it's bound to
    - Distinguish a genuinely missing port (not_found) from one blocked by
      permissions/scope (forbidden_or_scope)

    Use when debugging a port-related failure (e.g. PortNotUsable) that may
    span multiple projects - such as a VM in one project using a shared
    network port that belongs to another project.

    Args:
        port_id: The port's ID

    Returns:
        Port details (including project_id/project_name) in JSON format,
        or success=false with error_type on failure.
    """
    try:
        logger.info(f"Fetching port: {port_id}")
        result = _get_port(port_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)

    except Exception as e:
        error_msg = f"Error: Failed to fetch port - {e!s}"
        logger.error(error_msg)
        return error_msg
