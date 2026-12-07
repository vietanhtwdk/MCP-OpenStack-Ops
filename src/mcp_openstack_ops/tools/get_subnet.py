"""Tool implementation for get_subnet."""

import json

from ..functions import get_subnet as _get_subnet
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_subnet(subnet_id: str) -> str:
    """
    Get a single subnet by ID, admin-scoped across all projects, including
    allocation pool capacity and how many IPs are used vs. free.

    Use when checking IP exhaustion on a subnet, or looking up a subnet's
    CIDR/gateway/DHCP config directly by ID.

    Args:
        subnet_id: The subnet's ID

    Returns:
        Subnet details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching subnet: {subnet_id}")
        result = _get_subnet(subnet_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch subnet - {e!s}"
        logger.error(error_msg)
        return error_msg
