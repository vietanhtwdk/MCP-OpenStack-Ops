"""Tool implementation for get_hypervisor."""

import json

from ..functions import get_hypervisor as _get_hypervisor
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_hypervisor(hostname_or_id: str) -> str:
    """
    Get a single hypervisor by hostname or ID.

    Args:
        hostname_or_id: The hypervisor's hostname or ID

    Returns:
        Hypervisor details in JSON format, or success=false with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching hypervisor: {hostname_or_id}")
        result = _get_hypervisor(hostname_or_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch hypervisor - {e!s}"
        logger.error(error_msg)
        return error_msg
