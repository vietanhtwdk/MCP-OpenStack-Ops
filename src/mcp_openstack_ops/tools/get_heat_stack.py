"""Tool implementation for get_heat_stack."""

import json

from ..functions import get_heat_stack as _get_heat_stack
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_heat_stack(stack_id: str) -> str:
    """
    Get a single Heat stack by ID, including its resources.

    Args:
        stack_id: The stack's ID

    Returns:
        Stack details (including resources) in JSON format, or
        success=false with error_type ('not_found' or 'forbidden_or_scope')
        on failure.
    """
    try:
        logger.info(f"Fetching heat stack: {stack_id}")
        result = _get_heat_stack(stack_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch heat stack - {e!s}"
        logger.error(error_msg)
        return error_msg
