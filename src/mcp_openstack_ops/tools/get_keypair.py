"""Tool implementation for get_keypair."""

import json

from ..functions import get_keypair as _get_keypair
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_keypair(name: str, user: str | None = None) -> str:
    """
    Get a single SSH keypair by name.

    Args:
        name: The keypair's name
        user: User ID that owns the keypair (optional - defaults to the
            currently authenticated user)

    Returns:
        Keypair details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching keypair: {name} (user={user})")
        result = _get_keypair(name, user=user)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch keypair - {e!s}"
        logger.error(error_msg)
        return error_msg
