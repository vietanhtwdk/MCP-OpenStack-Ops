"""Tool implementation for get_security_group."""

import json

from ..functions import get_security_group as _get_security_group
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_security_group(security_group_id: str) -> str:
    """
    Get a single security group by ID with its rules, admin-scoped across
    all projects.

    Args:
        security_group_id: The security group's ID

    Returns:
        Security group details (including rules) in JSON format, or
        success=false with error_type ('not_found' or 'forbidden_or_scope')
        on failure.
    """
    try:
        logger.info(f"Fetching security group: {security_group_id}")
        result = _get_security_group(security_group_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch security group - {e!s}"
        logger.error(error_msg)
        return error_msg
