"""
OpenStack Network (Neutron) Service Functions

This module contains functions for managing networks, subnets, routers,
security groups, floating IPs, and other networking components.
"""

import logging
from typing import Any

# Configure logging
logger = logging.getLogger(__name__)


def _format_port(conn, port, name_cache: dict[str, str] | None = None) -> dict[str, Any]:
    """Build the standard port detail dict shared by get_port and list_ports."""
    from .common import dual_timestamp, resolve_project_name

    project_id = getattr(port, 'project_id', None) or getattr(port, 'tenant_id', None)
    return {
        'id': port.id,
        'name': getattr(port, 'name', '') or 'unnamed',
        'project_id': project_id,
        'project_name': resolve_project_name(conn, project_id, name_cache),
        'network_id': getattr(port, 'network_id', None),
        'fixed_ips': getattr(port, 'fixed_ips', []) or [],
        'mac_address': getattr(port, 'mac_address', None),
        'device_id': getattr(port, 'device_id', None) or None,
        'device_owner': getattr(port, 'device_owner', None) or None,
        'status': getattr(port, 'status', 'unknown'),
        'admin_state_up': getattr(port, 'is_admin_state_up', True),
        'binding_host_id': getattr(port, 'binding_host_id', None),
        'binding_vif_type': getattr(port, 'binding_vif_type', None),
        'security_groups': getattr(port, 'security_group_ids', []) or [],
        'created_at': dual_timestamp(getattr(port, 'created_at', None)),
    }


def get_port(port_id: str) -> dict[str, Any]:
    """
    Get a single Neutron port by ID, admin-scoped across all projects.

    Args:
        port_id: The port's ID

    Returns:
        Dict with success and port details, or success=False with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    from .common import classify_openstack_error

    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            port = conn.network.get_port(port_id)
        except Exception as e:
            error_type = classify_openstack_error(e)
            logger.warning(f"get_port({port_id}) failed: {error_type}: {e}")
            return {
                'success': False,
                'error_type': error_type,
                'message': f'Port "{port_id}" {"not found" if error_type == "not_found" else "not accessible (check scope/permissions)"}: {e!s}',
            }

        return {
            'success': True,
            'port': _format_port(conn, port),
        }
    except Exception as e:
        logger.error(f"Failed to get port {port_id}: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to get port: {e!s}',
        }


def list_ports(
    network: str | None = None,
    project: str | None = None,
    device_id: str | None = None,
    fixed_ip: str | None = None,
    all_projects: bool = True,
) -> dict[str, Any]:
    """
    List Neutron ports with flexible filtering, admin-scoped across all
    projects by default. Neutron already returns ports across every
    project for an admin token with no special query flag, so
    all_projects=False here means "narrow down to the current project",
    not "the API call needs a flag to see more".

    Args:
        network: Network name or ID to filter by (optional)
        project: Project name or ID to filter by (optional)
        device_id: Device ID (e.g. instance ID) to filter by (optional)
        fixed_ip: Fixed IP address to filter by (optional)
        all_projects: If False, narrow results to the current token's own
            project (default: True - see all projects)

    Returns:
        Dict with success, total_count, and ports (each including both
        project_id and project_name).
    """
    from .common import classify_openstack_error

    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        network_id = None
        if network:
            for net in conn.network.networks():
                if net.name == network or net.id == network:
                    network_id = net.id
                    break
            if network_id is None:
                return {
                    'success': False,
                    'error_type': 'not_found',
                    'message': f'Network "{network}" not found',
                    'total_count': 0,
                    'ports': [],
                }

        project_id = None
        if project:
            for proj in conn.identity.projects():
                if proj.name == project or proj.id == project:
                    project_id = proj.id
                    break
            if project_id is None:
                return {
                    'success': False,
                    'error_type': 'not_found',
                    'message': f'Project "{project}" not found',
                    'total_count': 0,
                    'ports': [],
                }

        query: dict[str, Any] = {}
        if network_id:
            query['network_id'] = network_id
        if project_id:
            query['project_id'] = project_id
        if device_id:
            query['device_id'] = device_id

        try:
            ports = list(conn.network.ports(**query))
        except Exception as e:
            error_type = classify_openstack_error(e)
            logger.warning(f"list_ports query failed: {error_type}: {e}")
            return {
                'success': False,
                'error_type': error_type,
                'message': f'Failed to list ports: {e!s}',
                'total_count': 0,
                'ports': [],
            }

        if fixed_ip:
            ports = [
                p for p in ports
                if any(fip.get('ip_address') == fixed_ip for fip in (getattr(p, 'fixed_ips', None) or []))
            ]

        if not all_projects:
            current_project_id = conn.current_project_id
            ports = [p for p in ports if getattr(p, 'project_id', None) == current_project_id]

        name_cache: dict[str, str] = {}
        results = [_format_port(conn, p, name_cache) for p in ports]

        return {
            'success': True,
            'total_count': len(results),
            'ports': results,
        }
    except Exception as e:
        logger.error(f"Failed to list ports: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to list ports: {e!s}',
            'total_count': 0,
            'ports': [],
        }


def get_network(network_id: str) -> dict[str, Any]:
    """
    Get a single network by ID, admin-scoped across all projects.

    Args:
        network_id: The network's ID

    Returns:
        Dict with success and network details, or success=False with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    from .common import classify_openstack_error, dual_timestamp, resolve_project_name

    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            network = conn.network.get_network(network_id)
        except Exception as e:
            error_type = classify_openstack_error(e)
            return {
                'success': False,
                'error_type': error_type,
                'message': f'Network "{network_id}" {"not found" if error_type == "not_found" else "not accessible (check scope/permissions)"}: {e!s}',
            }

        project_id = getattr(network, 'project_id', None) or getattr(network, 'tenant_id', None)
        return {
            'success': True,
            'network': {
                'id': network.id,
                'name': getattr(network, 'name', 'unnamed'),
                'status': getattr(network, 'status', 'unknown'),
                'admin_state_up': getattr(network, 'is_admin_state_up', True),
                'shared': getattr(network, 'is_shared', False),
                'external': getattr(network, 'is_router_external', False),
                'mtu': getattr(network, 'mtu', 1500),
                'subnet_ids': getattr(network, 'subnet_ids', []) or [],
                'project_id': project_id,
                'project_name': resolve_project_name(conn, project_id),
                'created_at': dual_timestamp(getattr(network, 'created_at', None)),
                'updated_at': dual_timestamp(getattr(network, 'updated_at', None)),
            },
        }
    except Exception as e:
        logger.error(f"Failed to get network {network_id}: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to get network: {e!s}',
        }


def get_subnet(subnet_id: str) -> dict[str, Any]:
    """
    Get a single subnet by ID, admin-scoped across all projects, including
    allocation pool capacity and how many IPs are used vs. free within it.

    Args:
        subnet_id: The subnet's ID

    Returns:
        Dict with success and subnet details, or success=False with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    import ipaddress

    from .common import classify_openstack_error, dual_timestamp, resolve_project_name

    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            subnet = conn.network.get_subnet(subnet_id)
        except Exception as e:
            error_type = classify_openstack_error(e)
            return {
                'success': False,
                'error_type': error_type,
                'message': f'Subnet "{subnet_id}" {"not found" if error_type == "not_found" else "not accessible (check scope/permissions)"}: {e!s}',
            }

        allocation_pools = getattr(subnet, 'allocation_pools', []) or []
        total_ips = 0
        for pool in allocation_pools:
            try:
                total_ips += int(ipaddress.ip_address(pool['end'])) - int(ipaddress.ip_address(pool['start'])) + 1
            except (KeyError, ValueError):
                continue

        used_ips = 0
        try:
            for port in conn.network.ports(network_id=getattr(subnet, 'network_id', None)):
                for fip in (getattr(port, 'fixed_ips', None) or []):
                    if fip.get('subnet_id') == subnet_id:
                        used_ips += 1
        except Exception as e:
            logger.warning(f"Could not count used IPs for subnet {subnet_id}: {e}")
            used_ips = None

        project_id = getattr(subnet, 'project_id', None) or getattr(subnet, 'tenant_id', None)
        return {
            'success': True,
            'subnet': {
                'id': subnet.id,
                'name': getattr(subnet, 'name', '') or 'unnamed',
                'network_id': getattr(subnet, 'network_id', None),
                'cidr': getattr(subnet, 'cidr', 'unknown'),
                'ip_version': getattr(subnet, 'ip_version', 4),
                'gateway_ip': getattr(subnet, 'gateway_ip', None),
                'enable_dhcp': getattr(subnet, 'is_dhcp_enabled', False),
                'allocation_pools': allocation_pools,
                'total_ips_in_pools': total_ips,
                'used_ips': used_ips,
                'free_ips': (total_ips - used_ips) if used_ips is not None else None,
                'dns_nameservers': getattr(subnet, 'dns_nameservers', []) or [],
                'project_id': project_id,
                'project_name': resolve_project_name(conn, project_id),
                'created_at': dual_timestamp(getattr(subnet, 'created_at', None)),
            },
        }
    except Exception as e:
        logger.error(f"Failed to get subnet {subnet_id}: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to get subnet: {e!s}',
        }


def get_router(router_id: str) -> dict[str, Any]:
    """
    Get a single router by ID, admin-scoped across all projects.

    Args:
        router_id: The router's ID

    Returns:
        Dict with success and router details, or success=False with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    from .common import classify_openstack_error, dual_timestamp, resolve_project_name

    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            router = conn.network.get_router(router_id)
        except Exception as e:
            error_type = classify_openstack_error(e)
            return {
                'success': False,
                'error_type': error_type,
                'message': f'Router "{router_id}" {"not found" if error_type == "not_found" else "not accessible (check scope/permissions)"}: {e!s}',
            }

        project_id = getattr(router, 'project_id', None) or getattr(router, 'tenant_id', None)
        return {
            'success': True,
            'router': {
                'id': router.id,
                'name': getattr(router, 'name', 'unnamed'),
                'status': getattr(router, 'status', 'unknown'),
                'admin_state_up': getattr(router, 'is_admin_state_up', True),
                'external_gateway_info': getattr(router, 'external_gateway_info', None),
                'routes': getattr(router, 'routes', []) or [],
                'project_id': project_id,
                'project_name': resolve_project_name(conn, project_id),
                'created_at': dual_timestamp(getattr(router, 'created_at', None)),
            },
        }
    except Exception as e:
        logger.error(f"Failed to get router {router_id}: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to get router: {e!s}',
        }


def get_security_group(security_group_id: str) -> dict[str, Any]:
    """
    Get a single security group by ID with its rules, admin-scoped across
    all projects.

    Args:
        security_group_id: The security group's ID

    Returns:
        Dict with success and security group details (including rules), or
        success=False with error_type ('not_found' or 'forbidden_or_scope')
        on failure.
    """
    from .common import classify_openstack_error, dual_timestamp, resolve_project_name

    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            sg = conn.network.get_security_group(security_group_id)
        except Exception as e:
            error_type = classify_openstack_error(e)
            return {
                'success': False,
                'error_type': error_type,
                'message': f'Security group "{security_group_id}" {"not found" if error_type == "not_found" else "not accessible (check scope/permissions)"}: {e!s}',
            }

        rules = []
        for rule in (getattr(sg, 'security_group_rules', None) or []):
            rules.append({
                'id': rule.get('id', 'unknown'),
                'direction': rule.get('direction', 'unknown'),
                'protocol': rule.get('protocol', 'any'),
                'port_range_min': rule.get('port_range_min'),
                'port_range_max': rule.get('port_range_max'),
                'remote_ip_prefix': rule.get('remote_ip_prefix'),
                'remote_group_id': rule.get('remote_group_id'),
                'ethertype': rule.get('ethertype', 'IPv4'),
            })

        project_id = getattr(sg, 'project_id', None) or getattr(sg, 'tenant_id', None)
        return {
            'success': True,
            'security_group': {
                'id': sg.id,
                'name': getattr(sg, 'name', 'unnamed'),
                'description': getattr(sg, 'description', ''),
                'rules': rules,
                'rule_count': len(rules),
                'project_id': project_id,
                'project_name': resolve_project_name(conn, project_id),
                'created_at': dual_timestamp(getattr(sg, 'created_at', None)),
            },
        }
    except Exception as e:
        logger.error(f"Failed to get security group {security_group_id}: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to get security group: {e!s}',
        }


def get_floating_ip(id_or_ip: str) -> dict[str, Any]:
    """
    Get a single floating IP by ID or IP address, admin-scoped across all
    projects.

    Args:
        id_or_ip: The floating IP's ID, or the IP address itself

    Returns:
        Dict with success and floating IP details, or success=False with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    from .common import classify_openstack_error, dual_timestamp, resolve_project_name

    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        fip = None
        try:
            fip = conn.network.get_ip(id_or_ip)
        except Exception as e:
            if classify_openstack_error(e) == 'not_found':
                # Not a valid ID - try matching by IP address instead
                for candidate in conn.network.ips():
                    if getattr(candidate, 'floating_ip_address', None) == id_or_ip:
                        fip = candidate
                        break
            else:
                return {
                    'success': False,
                    'error_type': classify_openstack_error(e),
                    'message': f'Floating IP "{id_or_ip}" not accessible (check scope/permissions): {e!s}',
                }

        if fip is None:
            return {
                'success': False,
                'error_type': 'not_found',
                'message': f'Floating IP "{id_or_ip}" not found',
            }

        project_id = getattr(fip, 'project_id', None) or getattr(fip, 'tenant_id', None)
        return {
            'success': True,
            'floating_ip': {
                'id': fip.id,
                'floating_ip_address': getattr(fip, 'floating_ip_address', 'unknown'),
                'fixed_ip_address': getattr(fip, 'fixed_ip_address', None),
                'port_id': getattr(fip, 'port_id', None),
                'router_id': getattr(fip, 'router_id', None),
                'status': getattr(fip, 'status', 'unknown'),
                'floating_network_id': getattr(fip, 'floating_network_id', 'unknown'),
                'project_id': project_id,
                'project_name': resolve_project_name(conn, project_id),
                'created_at': dual_timestamp(getattr(fip, 'created_at', None)),
                'description': getattr(fip, 'description', ''),
            },
        }
    except Exception as e:
        logger.error(f"Failed to get floating IP {id_or_ip}: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to get floating IP: {e!s}',
        }


def list_network_agents() -> dict[str, Any]:
    """
    List Neutron network agents (L3, DHCP, metadata, OVS, etc.) across the
    cluster, with their host, type, and alive/admin-state status.

    Returns:
        Dict with success, total_count, and agents.
    """
    from .common import classify_openstack_error, dual_timestamp

    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            agents = list(conn.network.agents())
        except Exception as e:
            return {
                'success': False,
                'error_type': classify_openstack_error(e),
                'message': f'Failed to list network agents: {e!s}',
                'total_count': 0,
                'agents': [],
            }

        results = []
        for a in agents:
            results.append({
                'id': a.id,
                'agent_type': getattr(a, 'agent_type', 'unknown'),
                'binary': getattr(a, 'binary', 'unknown'),
                'host': getattr(a, 'host', 'unknown'),
                'admin_state_up': getattr(a, 'admin_state_up', True),
                'alive': getattr(a, 'alive', False),
                'availability_zone': getattr(a, 'availability_zone', None),
                'heartbeat_timestamp': dual_timestamp(getattr(a, 'heartbeat_timestamp', None)),
            })

        return {
            'success': True,
            'total_count': len(results),
            'agents': results,
        }
    except Exception as e:
        logger.error(f"Failed to list network agents: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to list network agents: {e!s}',
            'total_count': 0,
            'agents': [],
        }


def list_network_rbac(network_id: str | None = None) -> dict[str, Any]:
    """
    List Neutron RBAC policies for networks, admin-scoped across all
    projects, showing which projects a network has been explicitly shared
    with (beyond the network's own owning project).

    Args:
        network_id: Network ID to filter by (optional - shows all network
            RBAC policies if omitted)

    Returns:
        Dict with success, total_count, and policies (each including the
        owning project's name and the target project's name, or "*" for
        shared-with-everyone).
    """
    from .common import classify_openstack_error, resolve_project_name

    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            policies = [p for p in conn.network.rbac_policies() if getattr(p, 'object_type', None) == 'network']
        except Exception as e:
            error_type = classify_openstack_error(e)
            return {
                'success': False,
                'error_type': error_type,
                'message': f'Failed to list network RBAC policies: {e!s}',
                'total_count': 0,
                'policies': [],
            }

        if network_id:
            policies = [p for p in policies if getattr(p, 'object_id', None) == network_id]

        name_cache: dict[str, str] = {}
        results = []
        for p in policies:
            owner_project_id = getattr(p, 'project_id', None) or getattr(p, 'tenant_id', None)
            target_project_id = getattr(p, 'target_project_id', None)
            results.append({
                'id': p.id,
                'network_id': getattr(p, 'object_id', None),
                'action': getattr(p, 'action', 'unknown'),
                'owner_project_id': owner_project_id,
                'owner_project_name': resolve_project_name(conn, owner_project_id, name_cache),
                'shared_to_project_id': target_project_id,
                'shared_to_project_name': 'ALL (shared to every project)' if target_project_id == '*'
                    else resolve_project_name(conn, target_project_id, name_cache),
            })

        return {
            'success': True,
            'total_count': len(results),
            'policies': results,
        }
    except Exception as e:
        logger.error(f"Failed to list network RBAC policies: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to list network RBAC policies: {e!s}',
            'total_count': 0,
            'policies': [],
        }


def get_network_details(network_name: str = "all") -> list[dict[str, Any]]:
    """
    Get detailed information about networks in current project.
    
    Args:
        network_name: Name of specific network or "all" for all networks
    
    Returns:
        List of network dictionaries with detailed information for current project
    """
    try:
        # Import here to avoid circular imports
        from ..connection import (
            get_current_project_id,
            get_openstack_connection,
            is_all_projects_allowed,
            validate_resource_ownership,
        )
        conn = get_openstack_connection()
        current_project_id = get_current_project_id()

        networks = []
        all_projects = is_all_projects_allowed()
        if all_projects:
            logger.warning("OS_ALLOW_ALL_PROJECTS enabled - skipping per-project ownership filtering for networks")

        if network_name.lower() == "all":
            for network in conn.network.networks():
                # Get project ID first
                network_project = getattr(network, 'project_id', None) or getattr(network, 'tenant_id', None)

                # Enhanced project validation with utility functions
                if (all_projects or
                    validate_resource_ownership(network, "Network") or
                    getattr(network, 'is_shared', False) or
                    getattr(network, 'is_router_external', False)):  # Include shared and external networks
                    
                    # Get subnets for this network with project validation
                    subnets = []
                    for subnet in conn.network.subnets():
                        if getattr(subnet, 'network_id', None) == network.id:
                            # Enhanced validation using utility functions
                            if all_projects or validate_resource_ownership(subnet, "Subnet"):
                                subnets.append({
                                    'id': subnet.id,
                                    'name': getattr(subnet, 'name', 'unnamed'),
                                    'cidr': getattr(subnet, 'cidr', 'unknown'),
                                    'ip_version': getattr(subnet, 'ip_version', 4),
                                    'gateway_ip': getattr(subnet, 'gateway_ip', None),
                                    'enable_dhcp': getattr(subnet, 'is_dhcp_enabled', False)
                                })

                    networks.append({
                        'id': network.id,
                        'name': getattr(network, 'name', 'unnamed'),
                        'status': getattr(network, 'status', 'unknown'),
                        'admin_state_up': getattr(network, 'is_admin_state_up', True),
                        'shared': getattr(network, 'is_shared', False),
                        'external': getattr(network, 'is_router_external', False),
                        'provider_network_type': getattr(network, 'provider_network_type', None),
                        'provider_physical_network': getattr(network, 'provider_physical_network', None),
                        'provider_segmentation_id': getattr(network, 'provider_segmentation_id', None),
                        'mtu': getattr(network, 'mtu', 1500),
                        'tenant_id': getattr(network, 'tenant_id', 'unknown'),
                        'project_id': network_project,
                        'created_at': str(getattr(network, 'created_at', 'unknown')),
                        'updated_at': str(getattr(network, 'updated_at', 'unknown')),
                        'subnets': subnets,
                        'subnet_count': len(subnets)
                    })
        else:
            # Get specific network
            for network in conn.network.networks():
                if getattr(network, 'name', '') == network_name or network.id == network_name:
                    # Check if network is accessible by current project
                    network_project = getattr(network, 'project_id', None) or getattr(network, 'tenant_id', None)
                    if (all_projects or
                        network_project == current_project_id or
                        getattr(network, 'is_shared', False) or
                        getattr(network, 'is_router_external', False)):

                        # Get subnets for this network
                        subnets = []
                        for subnet in conn.network.subnets():
                            if getattr(subnet, 'network_id', None) == network.id:
                                subnet_project = getattr(subnet, 'project_id', None) or getattr(subnet, 'tenant_id', None)
                                if all_projects or subnet_project == current_project_id:
                                    subnets.append({
                                        'id': subnet.id,
                                        'name': getattr(subnet, 'name', 'unnamed'),
                                        'cidr': getattr(subnet, 'cidr', 'unknown'),
                                        'ip_version': getattr(subnet, 'ip_version', 4),
                                        'gateway_ip': getattr(subnet, 'gateway_ip', None),
                                        'enable_dhcp': getattr(subnet, 'is_dhcp_enabled', False),
                                        'dns_nameservers': getattr(subnet, 'dns_nameservers', []),
                                        'allocation_pools': getattr(subnet, 'allocation_pools', [])
                                    })
                        
                        networks.append({
                            'id': network.id,
                            'name': getattr(network, 'name', 'unnamed'),
                            'status': getattr(network, 'status', 'unknown'),
                            'admin_state_up': getattr(network, 'is_admin_state_up', True),
                            'shared': getattr(network, 'is_shared', False),
                            'external': getattr(network, 'is_router_external', False),
                            'provider_network_type': getattr(network, 'provider_network_type', None),
                            'provider_physical_network': getattr(network, 'provider_physical_network', None),
                            'provider_segmentation_id': getattr(network, 'provider_segmentation_id', None),
                            'mtu': getattr(network, 'mtu', 1500),
                            'tenant_id': getattr(network, 'tenant_id', 'unknown'),
                            'project_id': network_project,
                            'created_at': str(getattr(network, 'created_at', 'unknown')),
                            'updated_at': str(getattr(network, 'updated_at', 'unknown')),
                            'subnets': subnets,
                            'subnet_count': len(subnets)
                        })
                        break
        
        return networks
        
    except Exception as e:
        logger.error(f"Failed to get network details: {e}")
        return [
            {
                'id': 'net-1', 'name': 'demo-network', 'status': 'ACTIVE',
                'admin_state_up': True, 'shared': False, 'external': False,
                'subnets': [], 'error': str(e)
            }
        ]


def set_networks(action: str, network_name: str | None = None, **kwargs) -> dict[str, Any]:
    """
    Manage networks (create, delete, update, list).
    
    Args:
        action: Action to perform (create, delete, update, list)
        network_name: Name of the network (required for create/delete/update)
        **kwargs: Additional parameters
    
    Returns:
        Result of the network operation
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()
        
        if action.lower() == 'create':
            if not network_name or not network_name.strip():
                return {
                    'success': False,
                    'message': 'Network name is required for create action'
                }
            
            # Network creation parameters
            create_params = {
                'name': network_name,
                'admin_state_up': kwargs.get('admin_state_up', True)
            }
            
            # Optional parameters
            if kwargs.get('description'):
                create_params['description'] = kwargs['description']
            if kwargs.get('shared') is not None:
                create_params['is_shared'] = kwargs['shared']
            if kwargs.get('external') is not None:
                create_params['is_router_external'] = kwargs['external']
            if kwargs.get('provider_network_type'):
                create_params['provider_network_type'] = kwargs['provider_network_type']
            if kwargs.get('provider_physical_network'):
                create_params['provider_physical_network'] = kwargs['provider_physical_network']
            if kwargs.get('provider_segmentation_id'):
                create_params['provider_segmentation_id'] = kwargs['provider_segmentation_id']
            if kwargs.get('mtu'):
                create_params['mtu'] = kwargs['mtu']
            
            network = conn.network.create_network(**create_params)
            return {
                'success': True,
                'message': f'Network "{network_name}" created successfully',
                'network': {
                    'id': network.id,
                    'name': network.name,
                    'status': network.status,
                    'admin_state_up': network.is_admin_state_up
                }
            }
            
        elif action.lower() == 'delete':
            if not network_name or not network_name.strip():
                return {
                    'success': False,
                    'message': 'Network name or ID is required for delete action'
                }
            
            # Find the network using secure project-scoped lookup
            from ..connection import (
                find_resource_by_name_or_id,
                get_openstack_connection,
            )
            conn = get_openstack_connection()
            
            network = find_resource_by_name_or_id(
                conn.network.networks(), 
                network_name, 
                "Network"
            )

            if not network:
                return {
                    'success': False,
                    'message': f'Network "{network_name}" not found or not accessible in current project'
                }

            conn.network.delete_network(network)
            return {
                'success': True,
                'message': f'Network "{network_name}" deleted successfully'
            }
            
        elif action.lower() == 'update':
            if not network_name or not network_name.strip():
                return {
                    'success': False,
                    'message': 'Network name or ID is required for update action'
                }
            
            # Find the network
            network = None
            for net in conn.network.networks():
                if getattr(net, 'name', '') == network_name or net.id == network_name:
                    network = net
                    break
            
            if not network:
                return {
                    'success': False,
                    'message': f'Network "{network_name}" not found'
                }
            
            # Update parameters
            update_params = {}
            if kwargs.get('description') is not None:
                update_params['description'] = kwargs['description']
            if kwargs.get('admin_state_up') is not None:
                update_params['admin_state_up'] = kwargs['admin_state_up']
            if kwargs.get('shared') is not None:
                update_params['is_shared'] = kwargs['shared']
            if kwargs.get('mtu'):
                update_params['mtu'] = kwargs['mtu']
            
            if update_params:
                updated_network = conn.network.update_network(network, **update_params)
                return {
                    'success': True,
                    'message': f'Network "{network_name}" updated successfully',
                    'network': {
                        'id': updated_network.id,
                        'name': updated_network.name,
                        'status': updated_network.status,
                        'admin_state_up': updated_network.is_admin_state_up
                    }
                }
            else:
                return {
                    'success': False,
                    'message': 'No update parameters provided'
                }
        
        elif action.lower() == 'list':
            # Use existing get_network_details function
            return get_network_details("all")
            
        else:
            return {
                'success': False,
                'message': f'Unsupported action: {action}. Supported actions: create, delete, update, list'
            }
    
    except Exception as e:
        logger.error(f"Network management failed: {e}")
        return {
            'success': False,
            'message': f'Network management failed: {e!s}'
        }


def get_security_groups() -> list[dict[str, Any]]:
    """
    Get list of security groups with rules for current project.
    
    Returns:
        List of security group dictionaries for current project
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection, is_all_projects_allowed
        conn = get_openstack_connection()
        current_project_id = conn.current_project_id
        security_groups = []

        all_projects = is_all_projects_allowed()
        if all_projects:
            logger.warning("OS_ALLOW_ALL_PROJECTS enabled - skipping per-project filtering for security groups")

        for sg in conn.network.security_groups():
            # Filter by current project
            sg_project_id = getattr(sg, 'project_id', None) or getattr(sg, 'tenant_id', None)
            if all_projects or sg_project_id == current_project_id:
                rules = []
                for rule in getattr(sg, 'security_group_rules', []):
                    rules.append({
                        'id': rule.get('id', 'unknown'),
                        'direction': rule.get('direction', 'unknown'),
                        'protocol': rule.get('protocol', 'any'),
                        'port_range_min': rule.get('port_range_min'),
                        'port_range_max': rule.get('port_range_max'),
                        'remote_ip_prefix': rule.get('remote_ip_prefix'),
                        'remote_group_id': rule.get('remote_group_id'),
                        'ethertype': rule.get('ethertype', 'IPv4')
                    })
                
                security_groups.append({
                    'id': sg.id,
                    'name': getattr(sg, 'name', 'unnamed'),
                    'description': getattr(sg, 'description', ''),
                    'tenant_id': getattr(sg, 'tenant_id', 'unknown'),
                    'project_id': getattr(sg, 'project_id', 'unknown'),
                    'created_at': str(getattr(sg, 'created_at', 'unknown')),
                    'updated_at': str(getattr(sg, 'updated_at', 'unknown')),
                    'rules': rules,
                    'rule_count': len(rules)
                })
        
        logger.info(f"Retrieved {len(security_groups)} security groups for project {current_project_id}")
        return security_groups
    except Exception as e:
        logger.error(f"Failed to get security groups: {e}")
        return [
            {
                'id': 'default-sg', 'name': 'default', 'description': 'Default security group',
                'rules': [{'direction': 'ingress', 'protocol': 'tcp', 'port_range_min': 22, 'port_range_max': 22}],
                'error': str(e)
            }
        ]


def get_floating_ips() -> list[dict[str, Any]]:
    """
    Get list of floating IPs for current project.
    
    Returns:
        List of floating IP dictionaries for current project
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection, is_all_projects_allowed
        conn = get_openstack_connection()
        current_project_id = conn.current_project_id
        floating_ips = []

        all_projects = is_all_projects_allowed()
        if all_projects:
            logger.warning("OS_ALLOW_ALL_PROJECTS enabled - skipping per-project filtering for floating IPs")

        for fip in conn.network.ips():
            # Filter by current project
            fip_project_id = getattr(fip, 'project_id', None) or getattr(fip, 'tenant_id', None)
            if all_projects or fip_project_id == current_project_id:
                floating_ips.append({
                    'id': fip.id,
                    'floating_ip_address': getattr(fip, 'floating_ip_address', 'unknown'),
                    'fixed_ip_address': getattr(fip, 'fixed_ip_address', None),
                    'port_id': getattr(fip, 'port_id', None),
                    'router_id': getattr(fip, 'router_id', None),
                    'status': getattr(fip, 'status', 'unknown'),
                    'tenant_id': getattr(fip, 'tenant_id', 'unknown'),
                    'project_id': getattr(fip, 'project_id', 'unknown'),
                    'floating_network_id': getattr(fip, 'floating_network_id', 'unknown'),
                    'created_at': str(getattr(fip, 'created_at', 'unknown')),
                    'updated_at': str(getattr(fip, 'updated_at', 'unknown')),
                    'description': getattr(fip, 'description', '')
                })
        
        logger.info(f"Retrieved {len(floating_ips)} floating IPs for project {current_project_id}")
        return floating_ips
    except Exception as e:
        logger.error(f"Failed to get floating IPs: {e}")
        return [
            {
                'id': 'fip-1', 'floating_ip_address': '192.168.1.100',
                'fixed_ip_address': None, 'status': 'DOWN', 'error': str(e)
            }
        ]


def set_floating_ip(action: str, **kwargs) -> dict[str, Any]:
    """
    Manage floating IPs (allocate, release, associate, disassociate).
    
    Args:
        action: Action to perform (allocate, release, associate, disassociate, list)
        **kwargs: Additional parameters depending on action
    
    Returns:
        Result of the floating IP operation
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()
        
        if action.lower() == 'list':
            floating_ips = []
            for fip in conn.network.ips():
                floating_ips.append({
                    'id': fip.id,
                    'floating_ip_address': getattr(fip, 'floating_ip_address', 'unknown'),
                    'fixed_ip_address': getattr(fip, 'fixed_ip_address', None),
                    'port_id': getattr(fip, 'port_id', None),
                    'status': getattr(fip, 'status', 'unknown')
                })
            return {
                'success': True,
                'floating_ips': floating_ips,
                'count': len(floating_ips)
            }
            
        elif action.lower() == 'allocate':
            network_name = kwargs.get('network', kwargs.get('network_name'))
            subnet_id = kwargs.get('subnet_id')
            
            if not network_name:
                return {
                    'success': False,
                    'message': 'network parameter is required for allocate action'
                }
            
            # Find the external network
            external_network = None
            for network in conn.network.networks():
                if (getattr(network, 'name', '') == network_name or network.id == network_name) and \
                   getattr(network, 'is_router_external', False):
                    external_network = network
                    break
            
            if not external_network:
                return {
                    'success': False,
                    'message': f'External network "{network_name}" not found'
                }
            
            create_params = {
                'floating_network_id': external_network.id
            }
            
            if subnet_id:
                create_params['subnet_id'] = subnet_id
            
            fip = conn.network.create_ip(**create_params)
            
            return {
                'success': True,
                'message': 'Floating IP allocated successfully',
                'floating_ip': {
                    'id': fip.id,
                    'floating_ip_address': getattr(fip, 'floating_ip_address', 'unknown'),
                    'status': getattr(fip, 'status', 'unknown'),
                    'floating_network_id': getattr(fip, 'floating_network_id', 'unknown')
                }
            }
            
        elif action.lower() == 'release':
            floating_ip_id = kwargs.get('floating_ip_id', kwargs.get('id'))
            floating_ip_address = kwargs.get('floating_ip_address', kwargs.get('ip'))
            
            if not floating_ip_id and not floating_ip_address:
                return {
                    'success': False,
                    'message': 'floating_ip_id or floating_ip_address is required for release action'
                }
            
            # Find the floating IP
            fip = None
            for f in conn.network.ips():
                if (floating_ip_id and f.id == floating_ip_id) or \
                   (floating_ip_address and getattr(f, 'floating_ip_address', '') == floating_ip_address):
                    fip = f
                    break
            
            if not fip:
                return {
                    'success': False,
                    'message': 'Floating IP not found'
                }
            
            conn.network.delete_ip(fip)
            
            return {
                'success': True,
                'message': f'Floating IP {getattr(fip, "floating_ip_address", fip.id)} released successfully'
            }
            
        elif action.lower() == 'associate':
            floating_ip_id = kwargs.get('floating_ip_id', kwargs.get('id'))
            floating_ip_address = kwargs.get('floating_ip_address', kwargs.get('ip'))
            port_id = kwargs.get('port_id')
            fixed_ip_address = kwargs.get('fixed_ip_address')
            
            if not floating_ip_id and not floating_ip_address:
                return {
                    'success': False,
                    'message': 'floating_ip_id or floating_ip_address is required'
                }
                
            if not port_id:
                return {
                    'success': False,
                    'message': 'port_id is required for associate action'
                }
            
            # Find the floating IP
            fip = None
            for f in conn.network.ips():
                if (floating_ip_id and f.id == floating_ip_id) or \
                   (floating_ip_address and getattr(f, 'floating_ip_address', '') == floating_ip_address):
                    fip = f
                    break
            
            if not fip:
                return {
                    'success': False,
                    'message': 'Floating IP not found'
                }
            
            update_params = {'port_id': port_id}
            if fixed_ip_address:
                update_params['fixed_ip_address'] = fixed_ip_address
            
            updated_fip = conn.network.update_ip(fip, **update_params)
            
            return {
                'success': True,
                'message': f'Floating IP {getattr(fip, "floating_ip_address", fip.id)} associated successfully',
                'floating_ip': {
                    'id': updated_fip.id,
                    'floating_ip_address': getattr(updated_fip, 'floating_ip_address', 'unknown'),
                    'fixed_ip_address': getattr(updated_fip, 'fixed_ip_address', None),
                    'port_id': getattr(updated_fip, 'port_id', None)
                }
            }
            
        elif action.lower() == 'disassociate':
            floating_ip_id = kwargs.get('floating_ip_id', kwargs.get('id'))
            floating_ip_address = kwargs.get('floating_ip_address', kwargs.get('ip'))
            
            if not floating_ip_id and not floating_ip_address:
                return {
                    'success': False,
                    'message': 'floating_ip_id or floating_ip_address is required'
                }
            
            # Find the floating IP
            fip = None
            for f in conn.network.ips():
                if (floating_ip_id and f.id == floating_ip_id) or \
                   (floating_ip_address and getattr(f, 'floating_ip_address', '') == floating_ip_address):
                    fip = f
                    break
            
            if not fip:
                return {
                    'success': False,
                    'message': 'Floating IP not found'
                }
            
            updated_fip = conn.network.update_ip(fip, port_id=None)
            
            return {
                'success': True,
                'message': f'Floating IP {getattr(fip, "floating_ip_address", fip.id)} disassociated successfully'
            }
        
        elif action.lower() == 'show':
            floating_ip_id = kwargs.get('floating_ip_id', kwargs.get('id'))
            floating_ip_address = kwargs.get('floating_ip_address', kwargs.get('ip'))
            
            if not floating_ip_id and not floating_ip_address:
                return {
                    'success': False,
                    'message': 'floating_ip_id or floating_ip_address is required for show action'
                }
            
            # Find the floating IP
            fip = None
            for f in conn.network.ips():
                if (floating_ip_id and f.id == floating_ip_id) or \
                   (floating_ip_address and getattr(f, 'floating_ip_address', '') == floating_ip_address):
                    fip = f
                    break
            
            if not fip:
                return {
                    'success': False,
                    'message': 'Floating IP not found'
                }
            
            return {
                'success': True,
                'floating_ip': {
                    'id': fip.id,
                    'floating_ip_address': getattr(fip, 'floating_ip_address', 'unknown'),
                    'fixed_ip_address': getattr(fip, 'fixed_ip_address', None),
                    'port_id': getattr(fip, 'port_id', None),
                    'router_id': getattr(fip, 'router_id', None),
                    'status': getattr(fip, 'status', 'unknown'),
                    'tenant_id': getattr(fip, 'tenant_id', 'unknown'),
                    'project_id': getattr(fip, 'project_id', 'unknown'),
                    'floating_network_id': getattr(fip, 'floating_network_id', 'unknown'),
                    'description': getattr(fip, 'description', ''),
                    'created_at': str(getattr(fip, 'created_at', 'unknown')),
                    'updated_at': str(getattr(fip, 'updated_at', 'unknown'))
                }
            }
            
        elif action.lower() == 'set':
            floating_ip_id = kwargs.get('floating_ip_id', kwargs.get('id'))
            floating_ip_address = kwargs.get('floating_ip_address', kwargs.get('ip'))
            
            if not floating_ip_id and not floating_ip_address:
                return {
                    'success': False,
                    'message': 'floating_ip_id or floating_ip_address is required for set action'
                }
            
            # Find the floating IP
            fip = None
            for f in conn.network.ips():
                if (floating_ip_id and f.id == floating_ip_id) or \
                   (floating_ip_address and getattr(f, 'floating_ip_address', '') == floating_ip_address):
                    fip = f
                    break
            
            if not fip:
                return {
                    'success': False,
                    'message': 'Floating IP not found'
                }
            
            # Update parameters
            update_params = {}
            if kwargs.get('description') is not None:
                update_params['description'] = kwargs['description']
            if kwargs.get('port_id') is not None:
                update_params['port_id'] = kwargs['port_id']
            if kwargs.get('fixed_ip_address') is not None:
                update_params['fixed_ip_address'] = kwargs['fixed_ip_address']
            
            if not update_params:
                return {
                    'success': False,
                    'message': 'No update parameters provided'
                }
            
            updated_fip = conn.network.update_ip(fip, **update_params)
            
            return {
                'success': True,
                'message': f'Floating IP {getattr(fip, "floating_ip_address", fip.id)} updated successfully',
                'floating_ip': {
                    'id': updated_fip.id,
                    'floating_ip_address': getattr(updated_fip, 'floating_ip_address', 'unknown'),
                    'fixed_ip_address': getattr(updated_fip, 'fixed_ip_address', None),
                    'port_id': getattr(updated_fip, 'port_id', None),
                    'description': getattr(updated_fip, 'description', '')
                }
            }
            
        elif action.lower() == 'unset':
            floating_ip_id = kwargs.get('floating_ip_id', kwargs.get('id'))
            floating_ip_address = kwargs.get('floating_ip_address', kwargs.get('ip'))
            
            if not floating_ip_id and not floating_ip_address:
                return {
                    'success': False,
                    'message': 'floating_ip_id or floating_ip_address is required for unset action'
                }
            
            # Find the floating IP
            fip = None
            for f in conn.network.ips():
                if (floating_ip_id and f.id == floating_ip_id) or \
                   (floating_ip_address and getattr(f, 'floating_ip_address', '') == floating_ip_address):
                    fip = f
                    break
            
            if not fip:
                return {
                    'success': False,
                    'message': 'Floating IP not found'
                }
            
            # Unset parameters (clear them)
            update_params = {}
            unset_properties = kwargs.get('properties', [])
            
            if 'description' in unset_properties:
                update_params['description'] = ''
            if 'port' in unset_properties:
                update_params['port_id'] = None
                update_params['fixed_ip_address'] = None
            
            if not update_params:
                return {
                    'success': False,
                    'message': 'No properties specified to unset'
                }
            
            updated_fip = conn.network.update_ip(fip, **update_params)
            
            return {
                'success': True,
                'message': f'Floating IP {getattr(fip, "floating_ip_address", fip.id)} properties unset successfully',
                'floating_ip': {
                    'id': updated_fip.id,
                    'floating_ip_address': getattr(updated_fip, 'floating_ip_address', 'unknown'),
                    'fixed_ip_address': getattr(updated_fip, 'fixed_ip_address', None),
                    'port_id': getattr(updated_fip, 'port_id', None)
                }
            }
        
        else:
            return {
                'success': False,
                'message': f'Unknown action "{action}". Supported: allocate, release, associate, disassociate, list, show, set, unset'
            }
            
    except Exception as e:
        logger.error(f"Failed to manage floating IP: {e}")
        return {
            'success': False,
            'message': f'Failed to manage floating IP: {e!s}',
            'error': str(e)
        }


def get_floating_ip_pools() -> list[dict[str, Any]]:
    """
    Get list of floating IP pools (external networks).
    
    Returns:
        List of floating IP pool dictionaries
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()
        pools = []
        
        for network in conn.network.networks():
            if getattr(network, 'is_router_external', False):
                # Count available and used floating IPs
                used_ips = 0
                total_ips = 0
                
                for subnet in conn.network.subnets():
                    if getattr(subnet, 'network_id', None) == network.id:
                        # Calculate total IPs from allocation pools
                        allocation_pools = getattr(subnet, 'allocation_pools', [])
                        for pool in allocation_pools:
                            # Simple IP range calculation (this could be more sophisticated)
                            total_ips += 100  # Placeholder calculation
                
                # Count used floating IPs
                for fip in conn.network.ips():
                    if getattr(fip, 'floating_network_id', None) == network.id:
                        used_ips += 1
                
                pools.append({
                    'id': network.id,
                    'name': getattr(network, 'name', 'unnamed'),
                    'network_id': network.id,
                    'total_ips': total_ips,
                    'used_ips': used_ips,
                    'available_ips': total_ips - used_ips,
                    'admin_state_up': getattr(network, 'is_admin_state_up', True)
                })
        
        return pools
    except Exception as e:
        logger.error(f"Failed to get floating IP pools: {e}")
        return [{
            'id': 'pool-error',
            'name': 'Error retrieving pools',
            'error': str(e)
        }]


def set_floating_ip_port_forwarding(action: str, **kwargs) -> dict[str, Any]:
    """
    Manage floating IP port forwarding rules.
    
    Args:
        action: Action to perform (create, delete, list, show, set)
        **kwargs: Additional parameters depending on action
    
    Returns:
        Result of the port forwarding operation
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()
        
        if action.lower() == 'list':
            floating_ip_id = kwargs.get('floating_ip_id')
            floating_ip_address = kwargs.get('floating_ip_address')
            
            if not floating_ip_id and not floating_ip_address:
                return {
                    'success': False,
                    'message': 'floating_ip_id or floating_ip_address is required for list action'
                }
            
            # Find the floating IP
            fip = None
            for f in conn.network.ips():
                if (floating_ip_id and f.id == floating_ip_id) or \
                   (floating_ip_address and getattr(f, 'floating_ip_address', '') == floating_ip_address):
                    fip = f
                    break
            
            if not fip:
                return {
                    'success': False,
                    'message': 'Floating IP not found'
                }
            
            # Get port forwarding rules for this floating IP
            port_forwardings = []
            try:
                for pf in conn.network.port_forwardings(floatingip=fip.id):
                    port_forwardings.append({
                        'id': pf.id,
                        'protocol': getattr(pf, 'protocol', 'unknown'),
                        'external_port': getattr(pf, 'external_port', 0),
                        'internal_port': getattr(pf, 'internal_port', 0),
                        'internal_ip_address': getattr(pf, 'internal_ip_address', 'unknown'),
                        'internal_port_id': getattr(pf, 'internal_port_id', None),
                        'description': getattr(pf, 'description', '')
                    })
            except Exception as e:
                logger.warning(f"Could not retrieve port forwarding rules: {e}")
                # Return empty list if port forwarding is not supported
                
            return {
                'success': True,
                'floating_ip_id': fip.id,
                'floating_ip_address': getattr(fip, 'floating_ip_address', 'unknown'),
                'port_forwardings': port_forwardings,
                'count': len(port_forwardings)
            }
            
        elif action.lower() == 'create':
            floating_ip_id = kwargs.get('floating_ip_id')
            floating_ip_address = kwargs.get('floating_ip_address')
            protocol = kwargs.get('protocol', 'tcp')
            external_port = kwargs.get('external_port')
            internal_port = kwargs.get('internal_port')
            internal_ip_address = kwargs.get('internal_ip_address')
            internal_port_id = kwargs.get('internal_port_id')
            description = kwargs.get('description', '')
            
            if not floating_ip_id and not floating_ip_address:
                return {
                    'success': False,
                    'message': 'floating_ip_id or floating_ip_address is required'
                }
                
            if not external_port or not internal_port:
                return {
                    'success': False,
                    'message': 'external_port and internal_port are required for create action'
                }
            
            # Find the floating IP
            fip = None
            for f in conn.network.ips():
                if (floating_ip_id and f.id == floating_ip_id) or \
                   (floating_ip_address and getattr(f, 'floating_ip_address', '') == floating_ip_address):
                    fip = f
                    break
            
            if not fip:
                return {
                    'success': False,
                    'message': 'Floating IP not found'
                }
            
            create_params = {
                'protocol': protocol,
                'external_port': external_port,
                'internal_port': internal_port
            }
            
            if internal_ip_address:
                create_params['internal_ip_address'] = internal_ip_address
            if internal_port_id:
                create_params['internal_port_id'] = internal_port_id
            if description:
                create_params['description'] = description
            
            try:
                pf = conn.network.create_port_forwarding(floatingip=fip.id, **create_params)
                return {
                    'success': True,
                    'message': 'Port forwarding rule created successfully',
                    'port_forwarding': {
                        'id': pf.id,
                        'protocol': getattr(pf, 'protocol', protocol),
                        'external_port': getattr(pf, 'external_port', external_port),
                        'internal_port': getattr(pf, 'internal_port', internal_port),
                        'internal_ip_address': getattr(pf, 'internal_ip_address', internal_ip_address)
                    }
                }
            except Exception as e:
                return {
                    'success': False,
                    'message': f'Failed to create port forwarding rule: {e!s}',
                    'note': 'Port forwarding may not be supported in this OpenStack deployment'
                }
                
        elif action.lower() == 'delete':
            floating_ip_id = kwargs.get('floating_ip_id')
            port_forwarding_id = kwargs.get('port_forwarding_id')
            
            if not floating_ip_id or not port_forwarding_id:
                return {
                    'success': False,
                    'message': 'floating_ip_id and port_forwarding_id are required for delete action'
                }
            
            try:
                conn.network.delete_port_forwarding(port_forwarding_id, floatingip=floating_ip_id)
                return {
                    'success': True,
                    'message': 'Port forwarding rule deleted successfully'
                }
            except Exception as e:
                return {
                    'success': False,
                    'message': f'Failed to delete port forwarding rule: {e!s}'
                }
                
        elif action.lower() == 'show':
            floating_ip_id = kwargs.get('floating_ip_id')
            port_forwarding_id = kwargs.get('port_forwarding_id')
            
            if not floating_ip_id or not port_forwarding_id:
                return {
                    'success': False,
                    'message': 'floating_ip_id and port_forwarding_id are required for show action'
                }
            
            try:
                pf = conn.network.get_port_forwarding(port_forwarding_id, floatingip=floating_ip_id)
                return {
                    'success': True,
                    'port_forwarding': {
                        'id': pf.id,
                        'protocol': getattr(pf, 'protocol', 'unknown'),
                        'external_port': getattr(pf, 'external_port', 0),
                        'internal_port': getattr(pf, 'internal_port', 0),
                        'internal_ip_address': getattr(pf, 'internal_ip_address', 'unknown'),
                        'internal_port_id': getattr(pf, 'internal_port_id', None),
                        'description': getattr(pf, 'description', ''),
                        'created_at': str(getattr(pf, 'created_at', 'unknown')),
                        'updated_at': str(getattr(pf, 'updated_at', 'unknown'))
                    }
                }
            except Exception as e:
                return {
                    'success': False,
                    'message': f'Failed to get port forwarding rule: {e!s}'
                }
                
        elif action.lower() == 'set':
            floating_ip_id = kwargs.get('floating_ip_id')
            port_forwarding_id = kwargs.get('port_forwarding_id')
            
            if not floating_ip_id or not port_forwarding_id:
                return {
                    'success': False,
                    'message': 'floating_ip_id and port_forwarding_id are required for set action'
                }
            
            update_params = {}
            if kwargs.get('description') is not None:
                update_params['description'] = kwargs['description']
            if kwargs.get('internal_ip_address'):
                update_params['internal_ip_address'] = kwargs['internal_ip_address']
            if kwargs.get('internal_port'):
                update_params['internal_port'] = kwargs['internal_port']
            if kwargs.get('internal_port_id'):
                update_params['internal_port_id'] = kwargs['internal_port_id']
            
            if not update_params:
                return {
                    'success': False,
                    'message': 'No update parameters provided'
                }
            
            try:
                pf = conn.network.update_port_forwarding(
                    port_forwarding_id, 
                    floatingip=floating_ip_id, 
                    **update_params
                )
                return {
                    'success': True,
                    'message': 'Port forwarding rule updated successfully',
                    'port_forwarding': {
                        'id': pf.id,
                        'protocol': getattr(pf, 'protocol', 'unknown'),
                        'external_port': getattr(pf, 'external_port', 0),
                        'internal_port': getattr(pf, 'internal_port', 0),
                        'internal_ip_address': getattr(pf, 'internal_ip_address', 'unknown')
                    }
                }
            except Exception as e:
                return {
                    'success': False,
                    'message': f'Failed to update port forwarding rule: {e!s}'
                }
        
        else:
            return {
                'success': False,
                'message': f'Unsupported action: {action}. Supported actions: create, delete, list, show, set'
            }
            
    except Exception as e:
        logger.error(f"Port forwarding management failed: {e}")
        return {
            'success': False,
            'message': f'Port forwarding management failed: {e!s}'
        }


def get_routers() -> list[dict[str, Any]]:
    """
    Get list of routers with detailed information for current project.
    
    Returns:
        List of router dictionaries for current project
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection, is_all_projects_allowed
        conn = get_openstack_connection()
        current_project_id = conn.current_project_id
        routers = []

        all_projects = is_all_projects_allowed()
        if all_projects:
            logger.warning("OS_ALLOW_ALL_PROJECTS enabled - skipping per-project filtering for routers")

        for router in conn.network.routers():
            # Filter by current project
            router_project_id = getattr(router, 'project_id', None) or getattr(router, 'tenant_id', None)
            if all_projects or router_project_id == current_project_id:
                # Get router interfaces (ports)
                interfaces = []
                try:
                    for port in conn.network.ports():
                        if getattr(port, 'device_id', '') == router.id and \
                           getattr(port, 'device_owner', '').startswith('network:router_interface'):
                            interfaces.append({
                                'port_id': port.id,
                                'subnet_id': getattr(port, 'fixed_ips', [{}])[0].get('subnet_id', 'unknown') if getattr(port, 'fixed_ips', []) else 'unknown',
                                'ip_address': getattr(port, 'fixed_ips', [{}])[0].get('ip_address', 'unknown') if getattr(port, 'fixed_ips', []) else 'unknown'
                            })
                except Exception as e:
                    logger.warning(f"Failed to get router interfaces for {router.id}: {e}")
                
                routers.append({
                    'id': router.id,
                    'name': getattr(router, 'name', 'unnamed'),
                    'status': getattr(router, 'status', 'unknown'),
                    'admin_state_up': getattr(router, 'is_admin_state_up', True),
                    'external_gateway_info': getattr(router, 'external_gateway_info', None),
                    'tenant_id': getattr(router, 'tenant_id', 'unknown'),
                    'project_id': getattr(router, 'project_id', 'unknown'),
                    'created_at': str(getattr(router, 'created_at', 'unknown')),
                    'updated_at': str(getattr(router, 'updated_at', 'unknown')),
                    'description': getattr(router, 'description', ''),
                    'ha': getattr(router, 'is_ha', False),
                    'distributed': getattr(router, 'is_distributed', False),
                    'interfaces': interfaces,
                    'interface_count': len(interfaces)
                })
        
        logger.info(f"Retrieved {len(routers)} routers for project {current_project_id}")
        return routers
    except Exception as e:
        logger.error(f"Failed to get routers: {e}")
        return [
            {
                'id': 'router-1', 'name': 'demo-router', 'status': 'ACTIVE',
                'admin_state_up': True, 'interfaces': [], 'error': str(e)
            }
        ]


def set_network_ports(action: str, port_name: str | None = None, **kwargs) -> dict[str, Any]:
    """
    Manage network ports.
    
    Args:
        action: Action to perform (list, show, create, delete, update)
        port_name: Name or ID of port (for specific operations)
        **kwargs: Additional parameters
    
    Returns:
        Result of the port operation
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()
        
        if action.lower() == 'list':
            ports = []
            for port in conn.network.ports():
                ports.append({
                    'id': port.id,
                    'name': getattr(port, 'name', 'unnamed'),
                    'network_id': getattr(port, 'network_id', 'unknown'),
                    'status': getattr(port, 'status', 'unknown'),
                    'admin_state_up': getattr(port, 'is_admin_state_up', True),
                    'device_id': getattr(port, 'device_id', ''),
                    'device_owner': getattr(port, 'device_owner', ''),
                    'mac_address': getattr(port, 'mac_address', 'unknown'),
                    'fixed_ips': getattr(port, 'fixed_ips', []),
                    'security_groups': getattr(port, 'security_group_ids', [])
                })
            return {
                'success': True,
                'ports': ports,
                'count': len(ports)
            }
            
        elif action.lower() == 'show':
            if not port_name:
                return {
                    'success': False,
                    'message': 'port_name is required for show action'
                }
            
            # Find the port
            for port in conn.network.ports():
                if getattr(port, 'name', '') == port_name or port.id == port_name:
                    return {
                        'success': True,
                        'port': {
                            'id': port.id,
                            'name': getattr(port, 'name', 'unnamed'),
                            'network_id': getattr(port, 'network_id', 'unknown'),
                            'status': getattr(port, 'status', 'unknown'),
                            'admin_state_up': getattr(port, 'is_admin_state_up', True),
                            'device_id': getattr(port, 'device_id', ''),
                            'device_owner': getattr(port, 'device_owner', ''),
                            'mac_address': getattr(port, 'mac_address', 'unknown'),
                            'fixed_ips': getattr(port, 'fixed_ips', []),
                            'security_groups': getattr(port, 'security_group_ids', []),
                            'created_at': str(getattr(port, 'created_at', 'unknown')),
                            'updated_at': str(getattr(port, 'updated_at', 'unknown'))
                        }
                    }
            
            return {
                'success': False,
                'message': f'Port "{port_name}" not found'
            }
            
        elif action.lower() == 'create':
            network_id = kwargs.get('network_id')
            name = kwargs.get('name', port_name)
            
            if not network_id:
                return {
                    'success': False,
                    'message': 'network_id is required for create action'
                }
            
            create_params = {'network_id': network_id}
            if name:
                create_params['name'] = name
            
            # Optional parameters
            if 'admin_state_up' in kwargs:
                create_params['is_admin_state_up'] = kwargs['admin_state_up']
            if 'fixed_ips' in kwargs:
                create_params['fixed_ips'] = kwargs['fixed_ips']
            if 'security_groups' in kwargs:
                create_params['security_group_ids'] = kwargs['security_groups']
            
            port = conn.network.create_port(**create_params)
            
            return {
                'success': True,
                'message': f'Port "{name or port.id}" created successfully',
                'port': {
                    'id': port.id,
                    'name': getattr(port, 'name', 'unnamed'),
                    'network_id': getattr(port, 'network_id', 'unknown'),
                    'status': getattr(port, 'status', 'unknown'),
                    'mac_address': getattr(port, 'mac_address', 'unknown')
                }
            }
            
        elif action.lower() == 'delete':
            if not port_name:
                return {
                    'success': False,
                    'message': 'port_name is required for delete action'
                }
            
            # Find the port using secure project-scoped lookup
            from ..connection import find_resource_by_name_or_id
            
            port = find_resource_by_name_or_id(
                conn.network.ports(), 
                port_name, 
                "Network Port"
            )
            
            if not port:
                return {
                    'success': False,
                    'message': f'Port "{port_name}" not found or not accessible in current project'
                }
                    
            conn.network.delete_port(port)
            return {
                'success': True,
                'message': f'Port "{port_name}" deleted successfully'
            }
            
        else:
            return {
                'success': False,
                'message': f'Unknown action "{action}". Supported: list, show, create, delete'
            }
            
    except Exception as e:
        logger.error(f"Failed to manage network port: {e}")
        return {
            'success': False,
            'message': f'Failed to manage network port: {e!s}',
            'error': str(e)
        }


def set_subnets(action: str, subnet_name: str | None = None, **kwargs) -> dict[str, Any]:
    """
    Manage network subnets.
    
    Args:
        action: Action to perform (list, show, create, delete, update)
        subnet_name: Name or ID of subnet (for specific operations)
        **kwargs: Additional parameters
    
    Returns:
        Result of the subnet operation
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()
        
        if action.lower() == 'list':
            subnets = []
            for subnet in conn.network.subnets():
                subnets.append({
                    'id': subnet.id,
                    'name': getattr(subnet, 'name', 'unnamed'),
                    'network_id': getattr(subnet, 'network_id', 'unknown'),
                    'cidr': getattr(subnet, 'cidr', 'unknown'),
                    'ip_version': getattr(subnet, 'ip_version', 4),
                    'gateway_ip': getattr(subnet, 'gateway_ip', None),
                    'enable_dhcp': getattr(subnet, 'is_dhcp_enabled', False),
                    'allocation_pools': getattr(subnet, 'allocation_pools', []),
                    'dns_nameservers': getattr(subnet, 'dns_nameservers', [])
                })
            return {
                'success': True,
                'subnets': subnets,
                'count': len(subnets)
            }
            
        elif action.lower() == 'show':
            if not subnet_name:
                return {
                    'success': False,
                    'message': 'subnet_name is required for show action'
                }
            
            # Find the subnet
            for subnet in conn.network.subnets():
                if getattr(subnet, 'name', '') == subnet_name or subnet.id == subnet_name:
                    return {
                        'success': True,
                        'subnet': {
                            'id': subnet.id,
                            'name': getattr(subnet, 'name', 'unnamed'),
                            'network_id': getattr(subnet, 'network_id', 'unknown'),
                            'cidr': getattr(subnet, 'cidr', 'unknown'),
                            'ip_version': getattr(subnet, 'ip_version', 4),
                            'gateway_ip': getattr(subnet, 'gateway_ip', None),
                            'enable_dhcp': getattr(subnet, 'is_dhcp_enabled', False),
                            'allocation_pools': getattr(subnet, 'allocation_pools', []),
                            'dns_nameservers': getattr(subnet, 'dns_nameservers', []),
                            'host_routes': getattr(subnet, 'host_routes', []),
                            'created_at': str(getattr(subnet, 'created_at', 'unknown')),
                            'updated_at': str(getattr(subnet, 'updated_at', 'unknown'))
                        }
                    }
            
            return {
                'success': False,
                'message': f'Subnet "{subnet_name}" not found'
            }
            
        elif action.lower() == 'create':
            network_id = kwargs.get('network_id')
            cidr = kwargs.get('cidr')
            name = kwargs.get('name', subnet_name)
            
            if not network_id:
                return {
                    'success': False,
                    'message': 'network_id is required for create action'
                }
                
            if not cidr:
                return {
                    'success': False,
                    'message': 'cidr is required for create action'
                }
            
            create_params = {
                'network_id': network_id,
                'cidr': cidr,
                'ip_version': kwargs.get('ip_version', 4)
            }
            
            if name:
                create_params['name'] = name
            if 'gateway_ip' in kwargs:
                create_params['gateway_ip'] = kwargs['gateway_ip']
            if 'enable_dhcp' in kwargs:
                create_params['is_dhcp_enabled'] = kwargs['enable_dhcp']
            if 'dns_nameservers' in kwargs:
                create_params['dns_nameservers'] = kwargs['dns_nameservers']
            if 'allocation_pools' in kwargs:
                create_params['allocation_pools'] = kwargs['allocation_pools']
            
            subnet = conn.network.create_subnet(**create_params)
            
            return {
                'success': True,
                'message': f'Subnet "{name or subnet.id}" created successfully',
                'subnet': {
                    'id': subnet.id,
                    'name': getattr(subnet, 'name', 'unnamed'),
                    'network_id': getattr(subnet, 'network_id', 'unknown'),
                    'cidr': getattr(subnet, 'cidr', 'unknown'),
                    'gateway_ip': getattr(subnet, 'gateway_ip', None)
                }
            }
            
        elif action.lower() == 'delete':
            if not subnet_name:
                return {
                    'success': False,
                    'message': 'subnet_name is required for delete action'
                }
            
            # Find the subnet using secure project-scoped lookup
            from ..connection import find_resource_by_name_or_id
            
            subnet = find_resource_by_name_or_id(
                conn.network.subnets(), 
                subnet_name, 
                "Subnet"
            )
            
            if not subnet:
                return {
                    'success': False,
                    'message': f'Subnet "{subnet_name}" not found or not accessible in current project'
                }
            
            conn.network.delete_subnet(subnet)
            return {
                'success': True,
                'message': f'Subnet "{subnet_name}" deleted successfully'
            }
            
        else:
            return {
                'success': False,
                'message': f'Unknown action "{action}". Supported: list, show, create, delete'
            }
            
    except Exception as e:
        logger.error(f"Failed to manage subnet: {e}")
        return {
            'success': False,
            'message': f'Failed to manage subnet: {e!s}',
            'error': str(e)
        }