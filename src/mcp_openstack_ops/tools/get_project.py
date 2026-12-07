"""Tool implementation for get_project."""

import json

from ..functions import get_project as _get_project
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_project(project_id_or_name: str) -> str:
    """
    Get a single project's basic info by ID or name - a lightweight
    alternative to get_project_details.

    Functions:
    - Resolve a project ID/name to id, name, description, enabled
    - Skips role assignments and resource usage entirely, unlike
      get_project_details - use this when you just need to confirm what a
      project ID refers to

    Use when you only need to identify a project (e.g. mapping an ID seen in
    another tool's output to its name) without the full detail dump.

    Args:
        project_id_or_name: The project's ID or name

    Returns:
        Compact project details in JSON format, or success=false with
        error_type on failure.
    """
    try:
        logger.info(f"Fetching project: {project_id_or_name}")
        result = _get_project(project_id_or_name)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)

    except Exception as e:
        error_msg = f"Error: Failed to fetch project - {e!s}"
        logger.error(error_msg)
        return error_msg
