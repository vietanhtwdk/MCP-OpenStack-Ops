"""Tool implementation for get_image."""

import json

from ..functions import get_image as _get_image
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_image(image_id: str) -> str:
    """
    Get a single Glance image by ID with its full properties.

    Args:
        image_id: The image's ID

    Returns:
        Image details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching image: {image_id}")
        result = _get_image(image_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch image - {e!s}"
        logger.error(error_msg)
        return error_msg
