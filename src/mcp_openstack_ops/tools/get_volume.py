"""Tool implementation for get_volume."""

import json

from ..functions import get_volume as _get_volume
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_volume(volume_id: str) -> str:
    """
    Get a single Cinder volume by ID, admin-scoped across all projects.

    Functions:
    - Show attachments, bootable/encrypted/multiattach flags, host, and the
      source image's metadata (volume_image_metadata) for a volume
    - Distinguish a genuinely missing volume (not_found) from one blocked by
      permissions/scope (forbidden_or_scope)

    Use when debugging a specific volume - e.g. checking which instance and
    host it's attached to, or what image it was created from.

    Args:
        volume_id: The volume's ID

    Returns:
        Volume details (including project_id/project_name) in JSON format,
        or success=false with error_type on failure.
    """
    try:
        logger.info(f"Fetching volume: {volume_id}")
        result = _get_volume(volume_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)

    except Exception as e:
        error_msg = f"Error: Failed to fetch volume - {e!s}"
        logger.error(error_msg)
        return error_msg
