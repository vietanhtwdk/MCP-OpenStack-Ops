"""Tool implementation for get_instance_action."""

import json

from ..functions import get_instance_action as _get_instance_action
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_instance_action(instance_id: str, request_id: str) -> str:
    """
    Get a single server action by request ID, with its full events and any
    tracebacks - the detail get_server_events only summarizes.

    Functions:
    - Drill into one specific action (e.g. "create") from a server's event
      history to see every scheduling retry/event and any traceback
    - Works across projects and for deleted instances (Nova keeps action
      history after deletion), admin-scoped

    Use after get_server_events has given you a request_id for an action you
    need the full event-by-event detail on - e.g. a build that retried
    across several hosts before failing.

    Args:
        instance_id: The server's ID (name is not accepted here)
        request_id: The action's request ID, from get_server_events

    Returns:
        Action details (events, tracebacks if present, project info) in
        JSON format, or success=false with error_type on failure.
    """
    try:
        logger.info(f"Fetching instance action: instance={instance_id}, request_id={request_id}")
        result = _get_instance_action(instance_id, request_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)

    except Exception as e:
        error_msg = f"Error: Failed to fetch instance action - {e!s}"
        logger.error(error_msg)
        return error_msg
