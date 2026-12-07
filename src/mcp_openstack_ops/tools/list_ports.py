"""Tool implementation for list_ports."""

import json

from ..functions import list_ports as _list_ports
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def list_ports(
    network: str | None = None,
    project: str | None = None,
    device_id: str | None = None,
    fixed_ip: str | None = None,
    all_projects: bool = True,
) -> str:
    """
    List Neutron ports with flexible filtering, admin-scoped across all
    projects by default.

    Functions:
    - Filter ports by network, project, device (e.g. instance ID), or fixed IP
    - See ports from every project on a shared network at once, including
      ports owned by a different project than the one being debugged
    - Each result includes both project_id and project_name

    Use when debugging port/network connectivity issues on a shared network
    (e.g. a jump/bastion network used across multiple tenant projects), or
    to find which port holds a specific fixed IP address.

    Args:
        network: Network name or ID to filter by (optional)
        project: Project name or ID to filter by (optional)
        device_id: Device ID (e.g. instance ID) to filter by (optional)
        fixed_ip: Fixed IP address to filter by (optional)
        all_projects: If False, narrow results to the current token's own
            project (default: True - see ports across all projects)

    Returns:
        List of ports with detailed information in JSON format.
    """
    try:
        logger.info(
            f"Listing ports (network={network}, project={project}, "
            f"device_id={device_id}, fixed_ip={fixed_ip}, all_projects={all_projects})"
        )
        result = _list_ports(
            network=network,
            project=project,
            device_id=device_id,
            fixed_ip=fixed_ip,
            all_projects=all_projects,
        )
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)

    except Exception as e:
        error_msg = f"Error: Failed to list ports - {e!s}"
        logger.error(error_msg)
        return error_msg
