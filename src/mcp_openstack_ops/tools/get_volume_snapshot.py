"""Tool implementation for get_volume_snapshot."""

import json

from ..functions import get_volume_snapshot as _get_volume_snapshot
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_volume_snapshot(snapshot_id: str) -> str:
    """
    Get a single volume snapshot by ID, admin-scoped across all projects.

    Args:
        snapshot_id: The snapshot's ID

    Returns:
        Snapshot details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching volume snapshot: {snapshot_id}")
        result = _get_volume_snapshot(snapshot_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch volume snapshot - {e!s}"
        logger.error(error_msg)
        return error_msg
