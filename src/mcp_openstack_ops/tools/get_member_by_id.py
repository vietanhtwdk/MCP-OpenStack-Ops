"""Tool implementation for get_member_by_id."""

import json

from ..functions import get_member_by_id as _get_member_by_id
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_member_by_id(member_id: str, pool_id: str) -> str:
    """
    Get a single Octavia pool member by its own ID, admin-scoped across all
    projects - unlike get_load_balancer_pool_members, which lists all
    members of a pool.

    Args:
        member_id: The member's ID
        pool_id: The ID of the pool this member belongs to (required by the
            Octavia API, which nests members under their pool)

    Returns:
        Member details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching member: {member_id} (pool={pool_id})")
        result = _get_member_by_id(member_id, pool_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch member - {e!s}"
        logger.error(error_msg)
        return error_msg
