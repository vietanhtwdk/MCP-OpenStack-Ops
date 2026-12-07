"""Tool implementation for get_resource_provider."""

import json

from ..functions import get_resource_provider as _get_resource_provider
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_resource_provider(hostname: str) -> str:
    """
    Get a single Placement resource provider by hostname (or UUID),
    including its resource inventory (VCPU/MEMORY_MB/DISK_GB totals).

    Args:
        hostname: The resource provider's name (hypervisor hostname) or UUID

    Returns:
        Resource provider details in JSON format, or success=false with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching resource provider: {hostname}")
        result = _get_resource_provider(hostname)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch resource provider - {e!s}"
        logger.error(error_msg)
        return error_msg
