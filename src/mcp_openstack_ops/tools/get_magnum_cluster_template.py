"""Tool implementation for get_magnum_cluster_template."""

import json

from ..functions import get_magnum_cluster_template as _get_magnum_cluster_template
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_magnum_cluster_template(template: str) -> str:
    """
    Get one Magnum cluster template by UUID or name, including all labels.

    Args:
        template: Template UUID or name

    Returns:
        Template details in JSON format, or success=false with error_type.
    """
    try:
        logger.info(f"Fetching Magnum cluster template: {template}")
        result = _get_magnum_cluster_template(template)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch Magnum cluster template - {e!s}"
        logger.error(error_msg)
        return error_msg
