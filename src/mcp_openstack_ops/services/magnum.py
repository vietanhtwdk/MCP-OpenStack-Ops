"""
OpenStack Container Infrastructure Management (Magnum) Service Functions

Read-only cluster, cluster template and nodegroup lookups. openstacksdk's
Magnum resources omit health_status, project info and nodegroups entirely,
so these go through raw requests with a recent API microversion.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

MAGNUM_HEADERS = {'OpenStack-API-Version': 'container-infra latest'}

# Template fields compared by diff_magnum_cluster_templates (labels are
# compared key-by-key separately).
_TEMPLATE_DIFF_FIELDS = (
    'coe', 'image_id', 'flavor_id', 'master_flavor_id', 'external_network_id',
    'fixed_network', 'fixed_subnet', 'network_driver', 'volume_driver',
    'docker_storage_driver', 'docker_volume_size', 'dns_nameserver',
    'keypair_id', 'apiserver_port', 'floating_ip_enabled', 'master_lb_enabled',
    'tls_disabled', 'registry_enabled', 'public', 'hidden', 'server_type',
    'cluster_distro', 'http_proxy', 'https_proxy', 'no_proxy', 'insecure_registry',
)


def _magnum_get(conn, path: str, params: dict[str, Any] | None = None) -> Any:
    """GET a Magnum path and return parsed JSON, raising on HTTP errors."""
    resp = conn.container_infrastructure_management.get(path, headers=MAGNUM_HEADERS, params=params)
    resp.raise_for_status()
    return resp.json()


def _error(e: Exception, what: str, identifier: str | None = None) -> dict[str, Any]:
    from .common import classify_openstack_error

    error_type = classify_openstack_error(e)
    target = f' "{identifier}"' if identifier else ''
    reason = {
        'not_found': 'not found',
        'forbidden_or_scope': 'not accessible (check scope/permissions)',
    }.get(error_type, 'failed')
    return {'success': False, 'error_type': error_type, 'message': f'{what}{target} {reason}: {e!s}'}


def _summarize_cluster(conn, c: dict[str, Any], name_cache: dict[str, str]) -> dict[str, Any]:
    from .common import dual_timestamp, resolve_project_name

    project_id = c.get('project_id')
    return {
        'id': c.get('uuid'),
        'name': c.get('name'),
        'status': c.get('status'),
        'status_reason': c.get('status_reason'),
        'health_status': c.get('health_status'),
        'health_status_reason': c.get('health_status_reason'),
        'project_id': project_id,
        'project_name': resolve_project_name(conn, project_id, name_cache),
        'cluster_template_id': c.get('cluster_template_id'),
        'master_count': c.get('master_count'),
        'node_count': c.get('node_count'),
        'coe_version': c.get('coe_version'),
        'api_address': c.get('api_address'),
        'created_at': dual_timestamp(c.get('created_at')),
        'updated_at': dual_timestamp(c.get('updated_at')),
    }


def list_magnum_clusters(all_projects: bool = True) -> dict[str, Any]:
    """
    List Magnum (COE) clusters with status, status_reason and health_status.

    Args:
        all_projects: List clusters across every project (default True); False
            narrows to the token's own project
    """
    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        # Magnum rejects an all_tenants filter (HTTP 400); an admin token
        # already lists every project's clusters. The list view is only a
        # summary (no project_id, status_reason or health_status_reason), so
        # each cluster is re-fetched for its detail view.
        clusters = []
        for summary in _magnum_get(conn, '/clusters').get('clusters', []):
            try:
                clusters.append(_magnum_get(conn, f"/clusters/{summary.get('uuid')}"))
            except Exception as e:
                logger.warning(f"Could not get detail for cluster {summary.get('uuid')}: {e}")
                clusters.append(summary)

        if not all_projects:
            current_project_id = conn.current_project_id
            clusters = [c for c in clusters if c.get('project_id') == current_project_id]

        name_cache: dict[str, str] = {}
        results = [_summarize_cluster(conn, c, name_cache) for c in clusters]
        return {'success': True, 'total_count': len(results), 'clusters': results}
    except Exception as e:
        logger.error(f"Failed to list Magnum clusters: {e}")
        return {**_error(e, 'Listing Magnum clusters'), 'total_count': 0, 'clusters': []}


def get_magnum_cluster(cluster: str) -> dict[str, Any]:
    """
    Get one Magnum cluster by UUID or name, with health detail, label
    provenance versus its template, and a nodegroup summary.
    """
    from .common import dual_timestamp

    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            c = _magnum_get(conn, f'/clusters/{cluster}')
        except Exception as e:
            return _error(e, 'Cluster', cluster)

        detail = _summarize_cluster(conn, c, {})
        detail.update({
            'stack_id': c.get('stack_id'),
            'keypair': c.get('keypair'),
            'flavor_id': c.get('flavor_id'),
            'master_flavor_id': c.get('master_flavor_id'),
            'master_addresses': c.get('master_addresses'),
            'node_addresses': c.get('node_addresses'),
            'master_lb_enabled': c.get('master_lb_enabled'),
            'floating_ip_enabled': c.get('floating_ip_enabled'),
            'create_timeout': c.get('create_timeout'),
            'labels': c.get('labels'),
            # Where each label came from relative to the cluster's template.
            'labels_added': c.get('labels_added'),
            'labels_overridden': c.get('labels_overridden'),
            'labels_skipped': c.get('labels_skipped'),
            'merge_labels': c.get('merge_labels'),
        })

        try:
            t = _magnum_get(conn, f"/clustertemplates/{c.get('cluster_template_id')}")
            detail['cluster_template'] = {'id': t.get('uuid'), 'name': t.get('name'), 'image_id': t.get('image_id')}
        except Exception as e:
            detail['cluster_template'] = {'id': c.get('cluster_template_id'), 'error': str(e)}

        try:
            groups = _magnum_get(conn, f"/clusters/{c.get('uuid')}/nodegroups").get('nodegroups', [])
            detail['nodegroups'] = [
                {'name': g.get('name'), 'role': g.get('role'), 'node_count': g.get('node_count'),
                 'status': g.get('status'), 'flavor_id': g.get('flavor_id')}
                for g in groups
            ]
        except Exception as e:
            detail['nodegroups'] = {'error': str(e)}

        return {'success': True, 'cluster': detail}
    except Exception as e:
        logger.error(f"Failed to get Magnum cluster {cluster}: {e}")
        return _error(e, 'Cluster', cluster)


def _summarize_template(t: dict[str, Any]) -> dict[str, Any]:
    return {
        'id': t.get('uuid'),
        'name': t.get('name'),
        'coe': t.get('coe'),
        'image_id': t.get('image_id'),
        'flavor_id': t.get('flavor_id'),
        'master_flavor_id': t.get('master_flavor_id'),
        'external_network_id': t.get('external_network_id'),
        'network_driver': t.get('network_driver'),
        'public': t.get('public'),
        'hidden': t.get('hidden'),
        'project_id': t.get('project_id'),
    }


def list_magnum_cluster_templates() -> dict[str, Any]:
    """List Magnum cluster templates (summary)."""
    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        templates = _magnum_get(conn, '/clustertemplates').get('clustertemplates', [])
        results = [_summarize_template(t) for t in templates]
        return {'success': True, 'total_count': len(results), 'cluster_templates': results}
    except Exception as e:
        logger.error(f"Failed to list Magnum cluster templates: {e}")
        return {**_error(e, 'Listing cluster templates'), 'total_count': 0, 'cluster_templates': []}


def get_magnum_cluster_template(template: str) -> dict[str, Any]:
    """Get one Magnum cluster template by UUID or name, including labels."""
    from .common import dual_timestamp

    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            t = _magnum_get(conn, f'/clustertemplates/{template}')
        except Exception as e:
            return _error(e, 'Cluster template', template)

        detail = _summarize_template(t)
        detail.update({k: t.get(k) for k in _TEMPLATE_DIFF_FIELDS if k not in detail})
        detail['labels'] = t.get('labels')
        detail['created_at'] = dual_timestamp(t.get('created_at'))
        detail['updated_at'] = dual_timestamp(t.get('updated_at'))
        return {'success': True, 'cluster_template': detail}
    except Exception as e:
        logger.error(f"Failed to get Magnum cluster template {template}: {e}")
        return _error(e, 'Cluster template', template)


def diff_magnum_cluster_templates(template_a: str, template_b: str) -> dict[str, Any]:
    """
    Compare two Magnum cluster templates (UUID or name): which scalar fields
    differ and which labels are only in one side or have different values.
    """
    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        sides = {}
        for key, ident in (('a', template_a), ('b', template_b)):
            try:
                sides[key] = _magnum_get(conn, f'/clustertemplates/{ident}')
            except Exception as e:
                return _error(e, 'Cluster template', ident)

        a, b = sides['a'], sides['b']
        field_diffs = {
            f: {'a': a.get(f), 'b': b.get(f)}
            for f in _TEMPLATE_DIFF_FIELDS if a.get(f) != b.get(f)
        }

        la, lb = a.get('labels') or {}, b.get('labels') or {}
        labels = {
            'only_in_a': {k: la[k] for k in la.keys() - lb.keys()},
            'only_in_b': {k: lb[k] for k in lb.keys() - la.keys()},
            'different': {k: {'a': la[k], 'b': lb[k]} for k in la.keys() & lb.keys() if la[k] != lb[k]},
        }

        return {
            'success': True,
            'template_a': {'id': a.get('uuid'), 'name': a.get('name')},
            'template_b': {'id': b.get('uuid'), 'name': b.get('name')},
            'identical': not field_diffs and not any(labels.values()),
            'field_differences': field_diffs,
            'label_differences': labels,
        }
    except Exception as e:
        logger.error(f"Failed to diff Magnum cluster templates: {e}")
        return _error(e, 'Diffing cluster templates')


def list_magnum_nodegroups(cluster: str) -> dict[str, Any]:
    """List the nodegroups of a Magnum cluster (UUID or name)."""
    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            groups = _magnum_get(conn, f'/clusters/{cluster}/nodegroups').get('nodegroups', [])
        except Exception as e:
            return {**_error(e, 'Cluster', cluster), 'total_count': 0, 'nodegroups': []}

        results = [
            {'id': g.get('uuid'), 'name': g.get('name'), 'role': g.get('role'),
             'node_count': g.get('node_count'), 'min_node_count': g.get('min_node_count'),
             'max_node_count': g.get('max_node_count'), 'status': g.get('status'),
             'flavor_id': g.get('flavor_id'), 'image_id': g.get('image_id'),
             'is_default': g.get('is_default')}
            for g in groups
        ]
        return {'success': True, 'cluster': cluster, 'total_count': len(results), 'nodegroups': results}
    except Exception as e:
        logger.error(f"Failed to list Magnum nodegroups for {cluster}: {e}")
        return {**_error(e, 'Cluster', cluster), 'total_count': 0, 'nodegroups': []}


def get_magnum_nodegroup(cluster: str, nodegroup: str) -> dict[str, Any]:
    """Get one nodegroup of a Magnum cluster (cluster and nodegroup by UUID or name)."""
    from .common import dual_timestamp

    try:
        from ..connection import get_openstack_connection
        conn = get_openstack_connection()

        try:
            g = _magnum_get(conn, f'/clusters/{cluster}/nodegroups/{nodegroup}')
        except Exception as e:
            return _error(e, 'Nodegroup', nodegroup)

        return {
            'success': True,
            'nodegroup': {
                'id': g.get('uuid'), 'name': g.get('name'), 'role': g.get('role'),
                'cluster_id': g.get('cluster_id'),
                'node_count': g.get('node_count'), 'min_node_count': g.get('min_node_count'),
                'max_node_count': g.get('max_node_count'),
                'status': g.get('status'), 'status_reason': g.get('status_reason'),
                'flavor_id': g.get('flavor_id'), 'image_id': g.get('image_id'),
                'is_default': g.get('is_default'), 'labels': g.get('labels'),
                'node_addresses': g.get('node_addresses'),
                'project_id': g.get('project_id'),
                'created_at': dual_timestamp(g.get('created_at')),
                'updated_at': dual_timestamp(g.get('updated_at')),
            },
        }
    except Exception as e:
        logger.error(f"Failed to get Magnum nodegroup {nodegroup}: {e}")
        return _error(e, 'Nodegroup', nodegroup)
