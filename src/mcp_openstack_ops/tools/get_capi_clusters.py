"""Tool implementation for get_capi_clusters."""

import json

from ..functions import get_capi_cluster as _get_capi_cluster
from ..functions import list_capi_clusters as _list_capi_clusters
from ..mcp_main import capi_tool
from ..paging import DEFAULT_PAGE_LIMIT, Page


@capi_tool
async def get_capi_clusters(cluster: str = "", namespace: str = "", limit: int = DEFAULT_PAGE_LIMIT,
                            marker: str = "", include_total_count: bool = False) -> str:
    """List Cluster API (CAPI) clusters on the management cluster, or show one.

    Exists only when the server sets CAPI_KUBECONFIG, a kubeconfig for the
    CAPI management cluster. With Magnum's CAPI driver the real state of each
    Kubernetes cluster lives there, not in OpenStack. Only get and list calls
    are made.

    The list gives each Cluster's phase, readiness conditions and failure
    reasons. Showing one returns the Cluster, OpenStackCluster,
    KubeadmControlPlane and Machine objects with their conditions and
    failure reasons; failing_conditions lists every condition that is not
    True. Use it to find why a Magnum cluster is stuck or unhealthy.

    Args:
        cluster: Optional CAPI cluster name (kube-xxxxx) or Magnum cluster
            UUID or name. When provided, show that cluster; otherwise list.
        namespace: Namespace to read (default CAPI_NAMESPACE, else magnum-system)
        limit: Most items to return (default 50, at most the server's LIST_MAX_LIMIT)
        marker: Pass next_marker from the previous page to read the next page
        include_total_count: Also return total_count, the number of all
            items; this lists the whole collection

    Returns:
        JSON string with the cluster, or one page of clusters with the page
        fields count, limit, has_next and next_marker (and total_count on
        request). Failures return success=false with error_type (not_found,
        forbidden_or_scope, not_configured, unreachable or error).
    """
    ns = namespace or None
    if cluster:
        result = _get_capi_cluster(cluster, namespace=ns)
    else:
        result = _list_capi_clusters(namespace=ns, page=Page(limit, marker, include_total_count))
    return json.dumps(result, indent=2, ensure_ascii=False, default=str)
