"""Tool implementation for get_network."""

import json

from ..functions import get_network as _get_network
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_network(network_id: str) -> str:
    """
    Get a single network by ID, admin-scoped across all projects.

    Use when you have a network ID (e.g. from a port or instance) and need
    its details directly, without searching get_network_details' full list.

    Args:
        network_id: The network's ID

    Returns:
        Network details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching network: {network_id}")
        result = _get_network(network_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch network - {e!s}"
        logger.error(error_msg)
        return error_msg
