"""
OpenStack Orchestration (Heat) Service Functions

This module contains functions for managing Heat stacks and orchestration operations.
"""

import logging
from typing import Any

# Configure logging
logger = logging.getLogger(__name__)


def get_heat_stack(stack_id: str) -> dict[str, Any]:
    """
    Get a single Heat stack by ID, including its resources.

    Note: unverified against a live cluster - this deployment's Heat
    service wasn't registered in the catalog at the time this was written.
    Built from the same SDK calls get_heat_stacks already uses correctly.

    Args:
        stack_id: The stack's ID

    Returns:
        Dict with success and stack details (including resources), or
        success=False with error_type ('not_found' or 'forbidden_or_scope')
        on failure.
    """
    from .common import classify_openstack_error, dual_timestamp

    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            stack = conn.orchestration.get_stack(stack_id)
        except Exception as e:
            error_type = classify_openstack_error(e)
            return {
                'success': False,
                'error_type': error_type,
                'message': f'Stack "{stack_id}" {"not found" if error_type == "not_found" else "not accessible (check scope/permissions)"}: {e!s}',
            }

        resources = []
        try:
            for r in conn.orchestration.resources(stack):
                resources.append({
                    'resource_name': getattr(r, 'resource_name', 'unknown'),
                    'resource_type': getattr(r, 'resource_type', 'unknown'),
                    'resource_status': getattr(r, 'resource_status', 'unknown'),
                    'physical_resource_id': getattr(r, 'physical_resource_id', None),
                })
        except Exception as e:
            logger.warning(f"Could not get resources for stack {stack_id}: {e}")

        project_id = getattr(stack, 'project_id', None)
        return {
            'success': True,
            'stack': {
                'id': stack.id,
                'name': stack.name,
                'status': getattr(stack, 'status', 'unknown'),
                'stack_status': getattr(stack, 'stack_status', 'unknown'),
                'stack_status_reason': getattr(stack, 'stack_status_reason', None),
                'project_id': project_id,
                'created_at': dual_timestamp(getattr(stack, 'created_at', None)),
                'updated_at': dual_timestamp(getattr(stack, 'updated_at', None)),
                'resources': resources,
                'resource_count': len(resources),
            },
        }
    except Exception as e:
        logger.error(f"Failed to get heat stack {stack_id}: {e}")
        return {
            'success': False,
            'error_type': classify_openstack_error(e),
            'message': f'Failed to get heat stack: {e!s}',
        }


def get_heat_stacks(all_projects: bool = False) -> list[dict[str, Any]]:
    """
    Get list of Heat stacks for current project.

    Note: Magnum clusters using the CAPI driver do not create Heat stacks at
    all - an empty result from this tool is expected for a CAPI-driver
    cluster, not necessarily a sign Heat is broken or misconfigured.

    Args:
        all_projects: If True, list stacks across every project instead of
            just the current one (default: False). OS_ALLOW_ALL_PROJECTS
            can also enable this cluster-wide.

    Returns:
        List of stack dictionaries for current project
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection, is_all_projects_allowed
        conn = get_openstack_connection()

        # Check if Heat service is available
        try:
            all_projects = all_projects or is_all_projects_allowed()
            if all_projects:
                logger.warning("OS_ALLOW_ALL_PROJECTS enabled - skipping per-project filtering for heat stacks")
            # Test Heat service availability
            stacks_kwargs = {"global_tenant": True} if all_projects else {}
            stacks_iterator = conn.orchestration.stacks(**stacks_kwargs)
            current_project_id = conn.current_project_id
            stacks = []

            for stack in stacks_iterator:
                # Filter stacks by current project
                stack_project_id = getattr(stack, 'project_id', None)
                if all_projects or stack_project_id == current_project_id:
                    stacks.append({
                        'id': stack.id,
                        'name': stack.name,
                        'status': stack.status,
                        'stack_status': getattr(stack, 'stack_status', 'unknown'),
                        'stack_status_reason': getattr(stack, 'stack_status_reason', ''),
                        'creation_time': str(getattr(stack, 'creation_time', 'unknown')),
                        'updated_time': str(getattr(stack, 'updated_time', 'unknown')),
                        'description': getattr(stack, 'description', ''),
                        'tags': getattr(stack, 'tags', []),
                        'timeout_mins': getattr(stack, 'timeout_mins', None),
                        'owner': getattr(stack, 'stack_owner', 'unknown'),
                        'project_id': stack_project_id
                    })
            
            logger.info(f"Retrieved {len(stacks)} stacks for project {current_project_id}")
            return stacks
            
        except AttributeError as attr_error:
            if "catalog_url" in str(attr_error):
                logger.error(f"Heat service not available in service catalog: {attr_error}")
                return [{
                    'id': 'heat-service-unavailable',
                    'name': 'Heat Service Not Available',
                    'status': 'SERVICE_UNAVAILABLE',
                    'stack_status': 'SERVICE_UNAVAILABLE',
                    'description': 'Heat orchestration service is not available or not configured in service catalog',
                    'error': 'Heat service endpoint not found in service catalog',
                    'recommendation': 'Please ensure Heat service is installed and properly configured in OpenStack'
                }]
            else:
                raise
        
    except Exception as e:
        logger.error(f"Failed to get stacks: {e}")
        return [
            {
                'id': 'error-stack', 
                'name': 'Error retrieving stacks', 
                'status': 'ERROR',
                'stack_status': 'ERROR', 
                'description': 'Failed to retrieve Heat stacks', 
                'error': str(e)
            }
        ]


def set_heat_stack(stack_name: str, action: str, **kwargs) -> dict[str, Any]:
    """
    Manage Heat stacks (create, delete, update).
    
    Args:
        stack_name: Name of the stack
        action: Action to perform (create, delete, update, abandon)
        **kwargs: Additional parameters (template, parameters)
    
    Returns:
        Result of the stack operation
    """
    try:
        # Import here to avoid circular imports
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()
        
        if action.lower() == 'create':
            template = kwargs.get('template')
            if not template:
                return {
                    'success': False,
                    'message': 'template parameter is required for create action'
                }
                
            stack = conn.orchestration.create_stack(
                name=stack_name,
                template=template,
                parameters=kwargs.get('parameters', {}),
                timeout=kwargs.get('timeout', 60),
                tags=kwargs.get('tags', [])
            )
            return {
                'success': True,
                'message': f'Stack "{stack_name}" creation started',
                'stack': {
                    'id': stack.id,
                    'name': stack.name,
                    'status': stack.stack_status
                }
            }
            
        elif action.lower() == 'delete':
            # Find the stack using secure project-scoped lookup
            from ..connection import find_resource_by_name_or_id
            conn = get_openstack_connection()
            
            stack = find_resource_by_name_or_id(
                conn.orchestration.stacks(), 
                stack_name, 
                "Heat stack"
            )
                    
            if not stack:
                return {
                    'success': False,
                    'message': f'Heat stack "{stack_name}" not found or not accessible in current project'
                }
                
            conn.orchestration.delete_stack(stack)
            return {
                'success': True,
                'message': f'Heat stack "{stack_name}" deletion started',
                'stack_id': stack.id
            }
            
        elif action.lower() == 'update':
            # Find the stack using secure project-scoped lookup
            from ..connection import find_resource_by_name_or_id
            conn = get_openstack_connection()
            
            stack = find_resource_by_name_or_id(
                conn.orchestration.stacks(), 
                stack_name, 
                "Heat stack"
            )
                    
            if not stack:
                return {
                    'success': False,
                    'message': f'Heat stack "{stack_name}" not found or not accessible in current project'
                }
                
            template = kwargs.get('template')
            if not template:
                return {
                    'success': False,
                    'message': 'template parameter is required for update action'
                }
                
            updated_stack = conn.orchestration.update_stack(
                stack,
                template=template,
                parameters=kwargs.get('parameters', {})
            )
            return {
                'success': True,
                'message': f'Heat stack "{stack_name}" update started',
                'stack': {
                    'id': updated_stack.id,
                    'name': updated_stack.name,
                    'status': updated_stack.stack_status
                }
            }
        else:
            return {
                'success': False,
                'message': f'Unknown action "{action}". Supported: create, delete, update'
            }
            
    except Exception as e:
        logger.error(f"Failed to manage stack: {e}")
        return {
            'success': False,
            'message': f'Failed to manage stack: {e!s}',
            'error': str(e)
        }