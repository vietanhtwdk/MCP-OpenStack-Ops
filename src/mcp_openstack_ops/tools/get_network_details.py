"""Tool implementation for get_network_details."""

import json
from datetime import datetime

from ..functions import get_network_details as _get_network_details
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_network_details(network_name: str = "all") -> str:
    """
    Provides detailed information for OpenStack networks, subnets, routers, and security groups.
    
    Functions:
    - Query configuration information for specified network or all networks
    - Check subnet configuration and IP allocation status per network

    Note: this does NOT include port information despite earlier docs claiming
    it did - use list_ports/get_port for port-level detail (fixed IPs, MAC,
    device binding, project ownership).
    
    Use when user requests network information, subnet details, router configuration, or network troubleshooting.
    
    Args:
        network_name: Name of network to query or "all" for all networks (default: "all")
        
    Returns:
        Network detailed information in JSON format with networks, subnets, routers, and security groups.
    """
    try:
        logger.info(f"Fetching network details: {network_name}")
        details = _get_network_details(network_name)
        
        result = {
            "timestamp": datetime.now().isoformat(), 
            "requested_network": network_name,
            "network_details": details
        }
        
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
        
    except Exception as e:
        error_msg = f"Error: Failed to fetch network information - {e!s}"
        logger.error(error_msg)
        return error_msg
