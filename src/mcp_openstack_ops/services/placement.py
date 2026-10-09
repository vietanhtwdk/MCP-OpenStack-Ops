"""
OpenStack Placement Service Functions

This module contains functions for querying resource provider allocations
and inventory. openstacksdk has no dedicated resource for allocations, so
that lookup goes through a raw request to the Placement API.
"""

import logging
from typing import Any

# Configure logging
logger = logging.getLogger(__name__)


def get_allocations(consumer_id: str) -> dict[str, Any]:
    """
    Get resource allocations for a consumer (typically an instance UUID) -
    which resource providers (hosts) it's actually consuming resources
    from, and how much.

    Args:
        consumer_id: The consumer's UUID (usually an instance ID)

    Returns:
        Dict with success and allocations, or success=False with
        error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    from .common import classify_openstack_error

    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            resp = conn.placement.get(f'/allocations/{consumer_id}')
            resp.raise_for_status()
        except Exception as e:
            error_type = classify_openstack_error(e)
            return {
                'success': False,
                'error_type': error_type,
                'message': f'Allocations for "{consumer_id}" {"not found" if error_type == "not_found" else "not accessible (check scope/permissions)"}: {e!s}',
            }

        data = resp.json().get('allocations', {})
        allocations = [
            {'resource_provider_id': rp_id, 'resources': info.get('resources', {}), 'generation': info.get('generation')}
            for rp_id, info in data.items()
        ]

        return {
            'success': True,
            'consumer_id': consumer_id,
            'allocations': allocations,
        }
    except Exception as e:
        logger.error(f"Failed to get allocations for {consumer_id}: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to get allocations: {e!s}',
        }


def get_resource_provider(hostname: str) -> dict[str, Any]:
    """
    Get a single Placement resource provider by hostname (or UUID).

    Args:
        hostname: The resource provider's name (hypervisor hostname) or UUID

    Returns:
        Dict with success and resource provider details, or success=False
        with error_type ('not_found' or 'forbidden_or_scope') on failure.
    """
    from .common import classify_openstack_error

    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        rp = None
        try:
            rp = conn.placement.get_resource_provider(hostname)
        except Exception as e:
            if classify_openstack_error(e) != 'not_found':
                return {
                    'success': False,
                    'error_type': classify_openstack_error(e),
                    'message': f'Resource provider "{hostname}" not accessible (check scope/permissions): {e!s}',
                }

        if rp is None:
            matches = list(conn.placement.resource_providers(name=hostname))
            rp = matches[0] if matches else None

        if rp is None:
            return {
                'success': False,
                'error_type': 'not_found',
                'message': f'Resource provider "{hostname}" not found',
            }

        inventories = {}
        try:
            inventories = {
                inv.resource_class: {'total': inv.total, 'reserved': getattr(inv, 'reserved', None),
                                      'allocation_ratio': getattr(inv, 'allocation_ratio', None)}
                for inv in conn.placement.resource_provider_inventories(rp.id)
            }
        except Exception as inv_e:
            logger.warning(f"Could not get inventory for resource provider {rp.id}: {inv_e}")

        return {
            'success': True,
            'resource_provider': {
                'id': rp.id,
                'name': getattr(rp, 'name', hostname),
                'generation': getattr(rp, 'generation', None),
                'parent_provider_uuid': getattr(rp, 'parent_provider_uuid', None),
                'root_provider_uuid': getattr(rp, 'root_provider_uuid', None),
                'inventories': inventories,
            },
        }
    except Exception as e:
        logger.error(f"Failed to get resource provider {hostname}: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to get resource provider: {e!s}',
        }
