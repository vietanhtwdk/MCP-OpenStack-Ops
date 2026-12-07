"""Tool implementation for get_amphora_by_id."""

import json

from ..functions import get_amphora_by_id as _get_amphora_by_id
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_amphora_by_id(amphora_id: str) -> str:
    """
    Get a single Octavia amphora by its own ID, admin-scoped across all
    projects.

    Args:
        amphora_id: The amphora's ID

    Returns:
        Amphora details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching amphora: {amphora_id}")
        result = _get_amphora_by_id(amphora_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch amphora - {e!s}"
        logger.error(error_msg)
        return error_msg
