"""Tool implementation for get_user."""

import json

from ..functions import get_user as _get_user
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_user(user_id: str) -> str:
    """
    Get a single Keystone user by ID.

    Args:
        user_id: The user's ID

    Returns:
        User details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching user: {user_id}")
        result = _get_user(user_id)
        return json.dumps(result, indent=2, ensure_ascii=False)
    except Exception as e:
        error_msg = f"Error: Failed to fetch user - {e!s}"
        logger.error(error_msg)
        return error_msg
