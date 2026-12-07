"""Tool implementation for get_allocations."""

import json

from ..functions import get_allocations as _get_allocations
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_allocations(consumer_id: str) -> str:
    """
    Get Placement resource allocations for a consumer (typically an
    instance UUID) - which resource providers (hosts) it's actually
    consuming resources from, and how much.

    Use when debugging scheduling/capacity issues - e.g. confirming an
    instance's real resource footprint vs. its flavor's nominal size.

    Args:
        consumer_id: The consumer's UUID (usually an instance ID)

    Returns:
        Allocations in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching allocations for consumer: {consumer_id}")
        result = _get_allocations(consumer_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch allocations - {e!s}"
        logger.error(error_msg)
        return error_msg
