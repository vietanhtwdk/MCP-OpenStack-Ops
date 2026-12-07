"""Tool implementation for get_volume_type."""

import json

from ..functions import get_volume_type as _get_volume_type
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_volume_type(volume_type_id: str) -> str:
    """
    Get a single volume type by ID, including its extra_specs.

    Args:
        volume_type_id: The volume type's ID

    Returns:
        Volume type details in JSON format, or success=false with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching volume type: {volume_type_id}")
        result = _get_volume_type(volume_type_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch volume type - {e!s}"
        logger.error(error_msg)
        return error_msg
