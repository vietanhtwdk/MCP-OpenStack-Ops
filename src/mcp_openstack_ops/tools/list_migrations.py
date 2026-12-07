"""Tool implementation for list_migrations."""

import json

from ..functions import list_migrations as _list_migrations
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def list_migrations(instance: str | None = None, host: str | None = None) -> str:
    """
    List server migrations (resize/cold/live), optionally filtered by
    instance or source/dest host.

    Args:
        instance: Instance ID to filter by (optional)
        host: Hostname to filter by - matches either source or dest host (optional)

    Returns:
        List of migrations in JSON format.
    """
    try:
        logger.info(f"Listing migrations (instance={instance}, host={host})")
        result = _list_migrations(instance=instance, host=host)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to list migrations - {e!s}"
        logger.error(error_msg)
        return error_msg
