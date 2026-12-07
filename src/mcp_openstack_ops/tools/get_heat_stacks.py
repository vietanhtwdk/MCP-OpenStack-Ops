"""Tool implementation for get_heat_stacks."""

import json
from datetime import datetime

from ..functions import get_heat_stacks as _get_heat_stacks
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_heat_stacks(all_projects: bool = False) -> str:
    """
    Get list of Heat orchestration stacks.

    Functions:
    - Query Heat stacks and their current status
    - Display stack creation and update timestamps
    - Show stack templates and resource information
    - Provide orchestration deployment information

    Note: a Magnum cluster using the CAPI driver (rather than the older Heat
    driver) does not create any Heat stacks - an empty result here is
    expected for a CAPI cluster, not a sign something is wrong.

    Use when user requests stack information, orchestration queries, or infrastructure-as-code status.

    Args:
        all_projects: If True, list stacks across every project instead of
            just the current one (default: False)

    Returns:
        List of Heat stacks with detailed information in JSON format.
    """
    try:
        logger.info(f"Fetching Heat stacks (all_projects={all_projects})")
        stacks = _get_heat_stacks(all_projects=all_projects)
        
        result = {
            "timestamp": datetime.now().isoformat(),
            "total_stacks": len(stacks),
            "stacks": stacks
        }
        
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
        
    except Exception as e:
        error_msg = f"Error: Failed to fetch Heat stacks - {e!s}"
        logger.error(error_msg)
        return error_msg
