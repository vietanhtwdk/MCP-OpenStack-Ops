"""Tool implementation for get_flavor."""

import json

from ..functions import get_flavor as _get_flavor
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_flavor(flavor_id: str) -> str:
    """
    Get a single flavor by ID, including its extra_specs.

    Args:
        flavor_id: The flavor's ID

    Returns:
        Flavor details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching flavor: {flavor_id}")
        result = _get_flavor(flavor_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch flavor - {e!s}"
        logger.error(error_msg)
        return error_msg
