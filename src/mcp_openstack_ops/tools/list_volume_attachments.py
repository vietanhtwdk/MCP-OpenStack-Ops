"""Tool implementation for list_volume_attachments."""

import json

from ..functions import list_volume_attachments as _list_volume_attachments
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def list_volume_attachments(volume: str | None = None, instance: str | None = None) -> str:
    """
    List Cinder volume attachments, optionally filtered by volume or
    instance ID.

    Args:
        volume: Volume ID to filter by (optional)
        instance: Instance ID to filter by (optional)

    Returns:
        List of volume attachments in JSON format.
    """
    try:
        logger.info(f"Listing volume attachments (volume={volume}, instance={instance})")
        result = _list_volume_attachments(volume=volume, instance=instance)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to list volume attachments - {e!s}"
        logger.error(error_msg)
        return error_msg
