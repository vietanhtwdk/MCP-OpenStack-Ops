"""Tool implementation for get_floating_ip."""

import json

from ..functions import get_floating_ip as _get_floating_ip
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_floating_ip(id_or_ip: str) -> str:
    """
    Get a single floating IP by ID or IP address, admin-scoped across all
    projects.

    Args:
        id_or_ip: The floating IP's ID, or the IP address itself

    Returns:
        Floating IP details in JSON format, or success=false with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching floating IP: {id_or_ip}")
        result = _get_floating_ip(id_or_ip)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch floating IP - {e!s}"
        logger.error(error_msg)
        return error_msg
