"""Tool implementation for list_magnum_cluster_templates."""

import json

from ..functions import list_magnum_cluster_templates as _list_magnum_cluster_templates
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def list_magnum_cluster_templates() -> str:
    """
    List Magnum cluster templates (image, flavors, network driver, visibility).

    Returns:
        Cluster templates summary in JSON format.
    """
    try:
        logger.info("Listing Magnum cluster templates")
        result = _list_magnum_cluster_templates()
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to list Magnum cluster templates - {e!s}"
        logger.error(error_msg)
        return error_msg
