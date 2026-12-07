"""
Cluster API (CAPI) management-cluster visibility - read-only.

With Magnum's CAPI driver, the authoritative state of a Kubernetes cluster
lives in the management cluster (Cluster / OpenStackCluster /
KubeadmControlPlane / Machine objects and the controllers reconciling
them), not in OpenStack. These functions read that state.

Configuration (environment):
    CAPI_KUBECONFIG              Path to a kubeconfig for the management
                                 cluster. REQUIRED - the default kubeconfig is
                                 deliberately never used, so the tools can't
                                 silently read an unrelated cluster.
    CAPI_KUBE_CONTEXT            Optional kubeconfig context name.
    CAPI_NAMESPACE               Namespace holding Magnum's CAPI objects
                                 (default: magnum-system).
    CAPI_CONTROLLER_NAMESPACES   Comma-separated controller namespaces to
                                 check (default: capi-system, capo-system,
                                 capi-kubeadm-bootstrap-system,
                                 capi-kubeadm-control-plane-system).

Only get/list calls are made; nothing here can modify the cluster.
"""

import json
import logging
import os
from typing import Any

from .. import settings
from ..connection import get_openstack_connection
from ..paging import Page
from .common import classify_openstack_error, dual_timestamp
from .magnum import _magnum_get

logger = logging.getLogger(__name__)

DEFAULT_CONTROLLER_NAMESPACES = (
    'capi-system',
    'capo-system',
    'capi-kubeadm-bootstrap-system',
    'capi-kubeadm-control-plane-system',
)

CLUSTER_NAME_LABEL = 'cluster.x-k8s.io/cluster-name'
CONTROL_PLANE_LABEL = 'cluster.x-k8s.io/control-plane'
MACHINE_DEPLOYMENT_LABEL = 'cluster.x-k8s.io/deployment-name'

CAPI_GROUP = 'cluster.x-k8s.io'
INFRA_GROUP = 'infrastructure.cluster.x-k8s.io'
CONTROLPLANE_GROUP = 'controlplane.cluster.x-k8s.io'


class CapiNotConfigured(Exception):
    """CAPI_KUBECONFIG is not set (or kubernetes client unavailable)."""


class _Clients:
    """Lazily-built Kubernetes API clients plus a group -> version cache."""

    def __init__(self, custom, core, apps, apis):
        self.custom = custom
        self.core = core
        self.apps = apps
        self.apis = apis
        self._versions: dict[str, str] = {}

    def version(self, group: str) -> str:
        """Preferred served version of an API group (CAPI moved v1beta1 -> v1beta2)."""
        if not self._versions:
            for g in self.apis.get_api_versions().groups:
                self._versions[g.name] = g.preferred_version.version
        if group not in self._versions:
            raise LookupError(f'API group "{group}" is not installed on the management cluster (CRDs missing?)')
        return self._versions[group]


_clients_cache: _Clients | None = None


def reset_capi_client_cache() -> None:
    global _clients_cache
    _clients_cache = None


def _get_clients() -> _Clients:
    global _clients_cache
    if _clients_cache is not None:
        return _clients_cache

    kubeconfig = settings.capi_kubeconfig()
    if not kubeconfig:
        raise CapiNotConfigured(
            'CAPI_KUBECONFIG is not set. Point it at a kubeconfig for the CAPI management cluster '
            '(optionally CAPI_KUBE_CONTEXT, CAPI_NAMESPACE).'
        )
    if not os.path.isfile(kubeconfig):
        raise CapiNotConfigured(f'CAPI_KUBECONFIG file not found: {kubeconfig}')

    try:
        from kubernetes import client, config
    except ImportError as e:
        raise CapiNotConfigured(f'kubernetes python client is not installed: {e}') from e

    api_client = config.new_client_from_config(
        config_file=kubeconfig,
        context=os.environ.get('CAPI_KUBE_CONTEXT') or None,
    )
    _clients_cache = _Clients(
        custom=client.CustomObjectsApi(api_client),
        core=client.CoreV1Api(api_client),
        apps=client.AppsV1Api(api_client),
        apis=client.ApisApi(api_client),
    )
    return _clients_cache


def _default_namespace() -> str:
    return settings.capi_namespace()


def _log_failure(e: Exception, message: str) -> None:
    """Missing configuration is an expected state, not an error worth ERROR logs."""
    if isinstance(e, CapiNotConfigured):
        logger.info(f"{message}: {e}")
    else:
        logger.error(f"{message}: {e}")


def _brief(e: Exception) -> str:
    """Short error text: kubernetes ApiException str() includes raw headers/body."""
    body = getattr(e, 'body', None)
    if body:
        try:
            return json.loads(body).get('message') or str(getattr(e, 'reason', e))
        except (ValueError, TypeError, AttributeError):
            pass
    return str(getattr(e, 'reason', None) or e)


def _error(e: Exception, what: str) -> dict[str, Any]:
    """Classify a Kubernetes/config failure into the shared error_type vocabulary."""
    if isinstance(e, CapiNotConfigured):
        return {'success': False, 'error_type': 'not_configured', 'message': str(e)}
    if isinstance(e, LookupError):
        return {'success': False, 'error_type': 'not_found', 'message': f'{what}: {e}'}

    status = getattr(e, 'status', None)  # kubernetes ApiException
    if status == 404:
        error_type = 'not_found'
    elif status in (401, 403):
        error_type = 'forbidden_or_scope'
    elif type(e).__name__ in ('MaxRetryError', 'NewConnectionError', 'ConnectTimeoutError', 'ProtocolError'):
        error_type = 'unreachable'
    else:
        error_type = 'error'
    return {'success': False, 'error_type': error_type, 'message': f'{what} failed: {_brief(e)}'}


# --------------------------------------------------------------------------
# Object helpers
# --------------------------------------------------------------------------

def _dig(obj: Any, *path: str, default: Any = None) -> Any:
    for key in path:
        if not isinstance(obj, dict) or key not in obj:
            return default
        obj = obj[key]
    return obj


def _conditions(obj: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalized status conditions (v1beta1 location, or v1beta2's deprecated copy)."""
    raw = _dig(obj, 'status', 'conditions') or _dig(obj, 'status', 'deprecated', 'v1beta1', 'conditions') or []
    return [
        {
            'type': c.get('type'),
            'status': c.get('status'),
            'severity': c.get('severity'),
            'reason': c.get('reason'),
            'message': c.get('message'),
            'last_transition': dual_timestamp(c.get('lastTransitionTime')),
        }
        for c in raw if isinstance(c, dict)
    ]


def _failing(conditions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Conditions that are not True (these carry the failure reasons)."""
    return [c for c in conditions if c.get('status') != 'True']


def _failure(obj: dict[str, Any]) -> dict[str, Any] | None:
    reason = _dig(obj, 'status', 'failureReason') or _dig(obj, 'status', 'deprecated', 'v1beta1', 'failureReason')
    message = _dig(obj, 'status', 'failureMessage') or _dig(obj, 'status', 'deprecated', 'v1beta1', 'failureMessage')
    if not reason and not message:
        return None
    return {'reason': reason, 'message': message}


def _object_summary(obj: dict[str, Any]) -> dict[str, Any]:
    """Common metadata + conditions block for any CAPI object."""
    conditions = _conditions(obj)
    return {
        'name': _dig(obj, 'metadata', 'name'),
        'namespace': _dig(obj, 'metadata', 'namespace'),
        'created_at': dual_timestamp(_dig(obj, 'metadata', 'creationTimestamp')),
        'deletion_timestamp': dual_timestamp(_dig(obj, 'metadata', 'deletionTimestamp')),
        'conditions': conditions,
        'failing_conditions': _failing(conditions),
        'failure': _failure(obj),
    }


def _list(clients: _Clients, group: str, plural: str, namespace: str, label_selector: str | None = None) -> list[dict[str, Any]]:
    resp = clients.custom.list_namespaced_custom_object(
        group, clients.version(group), namespace, plural,
        **({'label_selector': label_selector} if label_selector else {}),
    )
    return resp.get('items', [])


def _get_one(clients: _Clients, group: str, plural: str, namespace: str, name: str) -> dict[str, Any]:
    return clients.custom.get_namespaced_custom_object(group, clients.version(group), namespace, plural, name)


def _cluster_row(obj: dict[str, Any]) -> dict[str, Any]:
    row = _object_summary(obj)
    row.update({
        'phase': _dig(obj, 'status', 'phase'),
        'control_plane_ready': _dig(obj, 'status', 'controlPlaneReady'),
        'infrastructure_ready': _dig(obj, 'status', 'infrastructureReady'),
        'labels': _dig(obj, 'metadata', 'labels') or {},
    })
    return row


# --------------------------------------------------------------------------
# Magnum <-> CAPI mapping
# --------------------------------------------------------------------------

def _magnum_lookup(identifier: str) -> dict[str, Any] | None:
    """Find a Magnum cluster by UUID, name, or stack_id (= CAPI cluster name)."""
    conn = get_openstack_connection()
    try:
        return _magnum_get(conn, f'/clusters/{identifier}')
    except Exception as e:
        logger.debug("Magnum lookup by id or name failed (%s); scanning stack_id", type(e).__name__)
    for summary in _magnum_get(conn, '/clusters').get('clusters', []):
        if summary.get('stack_id') == identifier:
            return _magnum_get(conn, f"/clusters/{summary['uuid']}")
    return None


def map_magnum_to_capi_cluster(identifier: str) -> dict[str, Any]:
    """
    Map between a Magnum cluster and its CAPI management-cluster Cluster.

    With the CAPI driver, Magnum records the CAPI cluster name (kube-xxxxx)
    as the cluster's stack_id. Accepts a Magnum UUID, a Magnum name, or the
    CAPI cluster name itself. If CAPI_KUBECONFIG is configured, also confirms
    the Cluster object exists on the management cluster.
    """
    try:
        magnum = _magnum_lookup(identifier)
        if magnum is None:
            return {'success': False, 'error_type': 'not_found',
                    'message': f'No Magnum cluster matches "{identifier}" (UUID, name, or CAPI cluster name)'}

        capi_name = magnum.get('stack_id')
        result: dict[str, Any] = {
            'success': True,
            'magnum_cluster': {'id': magnum.get('uuid'), 'name': magnum.get('name'),
                               'status': magnum.get('status'), 'health_status': magnum.get('health_status')},
            'capi_cluster_name': capi_name,
            'namespace': _default_namespace(),
            'exists_on_management_cluster': None,
        }

        try:
            clients = _get_clients()
            _get_one(clients, CAPI_GROUP, 'clusters', _default_namespace(), capi_name)
            result['exists_on_management_cluster'] = True
        except CapiNotConfigured:
            result['management_cluster_check'] = 'skipped (CAPI_KUBECONFIG not configured)'
        except Exception as e:
            if getattr(e, 'status', None) == 404:
                result['exists_on_management_cluster'] = False
            else:
                result['management_cluster_check'] = _error(e, 'Management cluster check')['message']
        return result
    except Exception as e:
        _log_failure(e, f"Failed to map Magnum cluster {identifier}")
        return {'success': False, 'error_type': classify_openstack_error(e),
                'message': f'Failed to map cluster "{identifier}": {e!s}'}


def _resolve_capi_name(clients: _Clients, identifier: str, namespace: str) -> str:
    """Accept a CAPI cluster name directly, else fall back to a Magnum UUID/name."""
    try:
        _get_one(clients, CAPI_GROUP, 'clusters', namespace, identifier)
        return identifier
    except Exception as e:
        if getattr(e, 'status', None) != 404:
            raise
    magnum = _magnum_lookup(identifier)
    if magnum and magnum.get('stack_id'):
        mapped = magnum['stack_id']
        try:
            _get_one(clients, CAPI_GROUP, 'clusters', namespace, mapped)
        except Exception as e:
            if getattr(e, 'status', None) == 404:
                raise LookupError(
                    f'Magnum cluster "{magnum.get("name")}" maps to CAPI cluster "{mapped}", '
                    f'which does not exist in namespace "{namespace}" on the management cluster'
                ) from e
            raise
        return mapped
    raise LookupError(f'No CAPI cluster or Magnum cluster matches "{identifier}" in namespace "{namespace}"')


# --------------------------------------------------------------------------
# Public tools
# --------------------------------------------------------------------------

def list_capi_clusters(namespace: str | None = None, page: Page | None = None) -> dict[str, Any]:
    """List CAPI Cluster objects with phase, readiness conditions and failure reasons."""
    try:
        clients = _get_clients()
        ns = namespace or _default_namespace()
        objects = _list(clients, CAPI_GROUP, 'clusters', ns)
        rows = [_cluster_row(o) for o in (page.slice(objects) if page is not None else objects)]
        return {'success': True, 'namespace': ns, 'clusters': rows,
                **(page.fields(len(rows)) if page is not None else {'count': len(rows)})}
    except Exception as e:
        _log_failure(e, "Failed to list CAPI clusters")
        return {**_error(e, 'Listing CAPI clusters'), 'clusters': []}


def get_capi_cluster(cluster: str, namespace: str | None = None) -> dict[str, Any]:
    """
    Full CAPI status for one cluster: Cluster, OpenStackCluster,
    KubeadmControlPlane and Machines, each with conditions and failure
    reasons. `cluster` may be the CAPI cluster name (kube-xxxxx) or a
    Magnum UUID/name.
    """
    try:
        clients = _get_clients()
        ns = namespace or _default_namespace()
        name = _resolve_capi_name(clients, cluster, ns)
        selector = f'{CLUSTER_NAME_LABEL}={name}'
        sections_failed: dict[str, str] = {}

        cluster_obj = _get_one(clients, CAPI_GROUP, 'clusters', ns, name)
        result: dict[str, Any] = {'cluster': _cluster_row(cluster_obj)}

        # Infrastructure object the Cluster points at (OpenStackCluster).
        infra_ref = _dig(cluster_obj, 'spec', 'infrastructureRef') or {}
        try:
            if infra_ref.get('name'):
                infra_group = (infra_ref.get('apiGroup') or infra_ref.get('apiVersion', '').split('/')[0]) or INFRA_GROUP
                infra = _get_one(clients, infra_group, 'openstackclusters', ns, infra_ref['name'])
                row = _object_summary(infra)
                row['ready'] = _dig(infra, 'status', 'ready')
                result['openstack_cluster'] = row
        except Exception as e:
            sections_failed['openstack_cluster'] = _error(e, 'OpenStackCluster')['message']

        try:
            kcps = _list(clients, CONTROLPLANE_GROUP, 'kubeadmcontrolplanes', ns, selector)
            result['kubeadm_control_planes'] = []
            for kcp in kcps:
                row = _object_summary(kcp)
                row.update({
                    'version': _dig(kcp, 'spec', 'version'),
                    'replicas_desired': _dig(kcp, 'spec', 'replicas'),
                    'replicas': _dig(kcp, 'status', 'replicas'),
                    'ready_replicas': _dig(kcp, 'status', 'readyReplicas'),
                    'updated_replicas': _dig(kcp, 'status', 'updatedReplicas'),
                    'unavailable_replicas': _dig(kcp, 'status', 'unavailableReplicas'),
                    'initialized': _dig(kcp, 'status', 'initialized'),
                    'ready': _dig(kcp, 'status', 'ready'),
                })
                result['kubeadm_control_planes'].append(row)
        except Exception as e:
            sections_failed['kubeadm_control_planes'] = _error(e, 'KubeadmControlPlane')['message']

        try:
            machines = []
            for m in _list(clients, CAPI_GROUP, 'machines', ns, selector):
                row = _object_summary(m)
                labels = _dig(m, 'metadata', 'labels') or {}
                row.update({
                    'role': 'control-plane' if CONTROL_PLANE_LABEL in labels else 'worker',
                    'machine_deployment': labels.get(MACHINE_DEPLOYMENT_LABEL),
                    'phase': _dig(m, 'status', 'phase'),
                    'version': _dig(m, 'spec', 'version'),
                    'node_name': _dig(m, 'status', 'nodeRef', 'name'),
                    'provider_id': _dig(m, 'spec', 'providerID'),
                    'bootstrap_ready': _dig(m, 'status', 'bootstrapReady'),
                    'infrastructure_ready': _dig(m, 'status', 'infrastructureReady'),
                })
                machines.append(row)
            result['machines'] = machines
            result['machine_summary'] = {
                'total': len(machines),
                'by_phase': {p: sum(1 for m in machines if m['phase'] == p) for p in {m['phase'] for m in machines}},
                'with_failures': [m['name'] for m in machines if m['failure'] or m['failing_conditions']],
            }
        except Exception as e:
            sections_failed['machines'] = _error(e, 'Machine')['message']

        result['success'] = True
        result['capi_cluster_name'] = name
        result['namespace'] = ns
        if sections_failed:
            result['sections_failed'] = sections_failed
        return result
    except Exception as e:
        _log_failure(e, f"Failed to get CAPI cluster {cluster}")
        return _error(e, f'Getting CAPI cluster "{cluster}"')


def get_capi_controller_health(namespaces: list[str] | None = None) -> dict[str, Any]:
    """
    Health of the CAPI/CAPO controllers: per namespace, Deployment readiness
    and Pod status (phase, readiness, restarts, waiting/terminated reasons).
    """
    try:
        clients = _get_clients()
        explicit = namespaces is not None
        if namespaces is None:
            env = os.environ.get('CAPI_CONTROLLER_NAMESPACES', '').strip()
            explicit = bool(env)
            namespaces = [n.strip() for n in env.split(',') if n.strip()] or list(DEFAULT_CONTROLLER_NAMESPACES)

        # When the caller didn't choose namespaces, only the core CAPI and
        # OpenStack-provider controllers are required; the kubeadm provider
        # namespaces are reported if present but their absence isn't a fault.
        required = set(namespaces) if explicit else set(DEFAULT_CONTROLLER_NAMESPACES[:2])

        report = []
        for ns in namespaces:
            entry: dict[str, Any] = {'namespace': ns, 'required': ns in required}
            try:
                try:
                    clients.core.read_namespace(ns)
                except Exception as ns_e:
                    if getattr(ns_e, 'status', None) == 404:
                        entry.update({'present': False, 'healthy': False if ns in required else None,
                                      'message': f'namespace "{ns}" does not exist (provider not installed?)'})
                        report.append(entry)
                        continue
                    raise
                entry['present'] = True
                deployments = clients.apps.list_namespaced_deployment(ns).items
                entry['deployments'] = [
                    {
                        'name': d.metadata.name,
                        'desired': d.spec.replicas,
                        'ready': d.status.ready_replicas or 0,
                        'available': d.status.available_replicas or 0,
                        'healthy': (d.status.ready_replicas or 0) >= (d.spec.replicas or 0),
                        'failing_conditions': [
                            {'type': c.type, 'status': c.status, 'reason': c.reason, 'message': c.message}
                            for c in (d.status.conditions or []) if c.status != 'True'
                        ],
                    }
                    for d in deployments
                ]
                pods = []
                for p in clients.core.list_namespaced_pod(ns).items:
                    statuses = p.status.container_statuses or []
                    waiting = [s.state.waiting.reason for s in statuses if s.state and s.state.waiting]
                    last_term = [
                        {'reason': s.last_state.terminated.reason, 'exit_code': s.last_state.terminated.exit_code}
                        for s in statuses if s.last_state and s.last_state.terminated
                    ]
                    pods.append({
                        'name': p.metadata.name,
                        'phase': p.status.phase,
                        'ready': bool(statuses) and all(s.ready for s in statuses),
                        'restarts': sum(s.restart_count for s in statuses),
                        'node': p.spec.node_name,
                        'waiting_reasons': waiting,
                        'last_terminated': last_term,
                    })
                entry['pods'] = pods
                entry['healthy'] = bool(deployments) and all(d['healthy'] for d in entry['deployments']) \
                    and all(p['ready'] for p in pods)
            except Exception as e:
                if getattr(e, 'status', None) == 404:
                    entry['error_type'] = 'not_found'
                    entry['message'] = f'namespace "{ns}" does not exist'
                else:
                    entry.update({k: v for k, v in _error(e, f'Namespace {ns}').items() if k != 'success'})
            report.append(entry)

        return {
            'success': True,
            'all_healthy': all(e.get('healthy') for e in report if e['required']),
            'missing_namespaces': [e['namespace'] for e in report if e.get('present') is False],
            'namespaces': report,
        }
    except Exception as e:
        _log_failure(e, "Failed to get CAPI controller health")
        return _error(e, 'Getting CAPI controller health')
