"""Tool implementation for get_role."""

import json

from ..functions import get_role as _get_role
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_role(role_id: str) -> str:
    """
    Get a single Keystone role by ID.

    Args:
        role_id: The role's ID

    Returns:
        Role details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching role: {role_id}")
        result = _get_role(role_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch role - {e!s}"
        logger.error(error_msg)
        return error_msg
