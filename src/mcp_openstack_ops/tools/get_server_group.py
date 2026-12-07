"""Tool implementation for get_server_group."""

import json

from ..functions import get_server_group as _get_server_group
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_server_group(server_group_id: str) -> str:
    """
    Get a single server group by ID.

    Args:
        server_group_id: The server group's ID

    Returns:
        Server group details in JSON format, or success=false with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching server group: {server_group_id}")
        result = _get_server_group(server_group_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch server group - {e!s}"
        logger.error(error_msg)
        return error_msg
