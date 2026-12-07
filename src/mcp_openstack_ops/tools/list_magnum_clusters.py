"""Tool implementation for list_magnum_clusters."""

import json

from ..functions import list_magnum_clusters as _list_magnum_clusters
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def list_magnum_clusters(all_projects: bool = True) -> str:
    """
    List Magnum (COE) clusters across projects with status, status_reason,
    health_status and health_status_reason (per-node Ready/API checks).

    Use to see which Kubernetes clusters exist and whether they are healthy.

    Args:
        all_projects: List every project's clusters (default True); False
            narrows to the token's own project

    Returns:
        Clusters (with project_id/project_name) in JSON format.
    """
    try:
        logger.info(f"Listing Magnum clusters (all_projects={all_projects})")
        result = _list_magnum_clusters(all_projects=all_projects)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to list Magnum clusters - {e!s}"
        logger.error(error_msg)
        return error_msg
