"""Tool implementation for get_magnum_clusters."""

import json

from fastmcp.exceptions import ToolError

from ..connection import CrossProjectReadError, require_cross_project_read
from ..functions import get_magnum_cluster as _get_magnum_cluster
from ..functions import list_magnum_clusters as _list_magnum_clusters
from ..mcp_main import READ_ONLY_TOOL, mcp
from ..paging import DEFAULT_PAGE_LIMIT, Page


@mcp.tool(annotations=READ_ONLY_TOOL)
async def get_magnum_clusters(cluster: str = "", all_projects: bool = False, limit: int = DEFAULT_PAGE_LIMIT,
                              marker: str = "", include_total_count: bool = False) -> str:
    """List Magnum (COE) Kubernetes clusters of the current project, or show one.

    The list gives each cluster's status, status_reason, health_status and
    health_status_reason (per-node Ready/API checks) with project_id and
    project_name. Showing one cluster adds addresses, labels plus
    labels_added/overridden/skipped (how its labels differ from its
    template), and the template and nodegroup summary. Use it to see which
    clusters exist and whether they are healthy.

    Args:
        cluster: Optional cluster UUID or name. When provided, show that
            cluster; otherwise list clusters.
        all_projects: If True, list every project's clusters the credential's
            Magnum policy allows; rows carry project_id and project_name, and
            scope.warning flags a result narrowed to the current project.
            Requires ALLOW_CROSS_PROJECT_READ=true on the server. Default
            False keeps the current project's clusters, filtered after the
            page is read, so a page can hold fewer than limit clusters.
        limit: Most items to return (default 50, at most the server's LIST_MAX_LIMIT)
        marker: Pass next_marker from the previous page to read the next page
        include_total_count: Also return total_count, the number of all
            items; this lists the whole collection

    Returns:
        JSON string with the cluster, or one page of clusters with the page
        fields count, limit, has_next and next_marker (and total_count on
        request). Failures return success=false with error_type (not_found,
        forbidden_or_scope or error).
    """
    page = Page(limit, marker, include_total_count)
    if cluster:
        if all_projects:
            raise ToolError("get_magnum_clusters: all_projects applies only to the list; "
                            "omit cluster")
        return json.dumps(_get_magnum_cluster(cluster), indent=2, ensure_ascii=False, default=str)
    if all_projects:
        try:
            require_cross_project_read()
        except CrossProjectReadError as error:
            raise ToolError(f"OpenStack query failed: get_magnum_clusters - {error}") from None
    result = _list_magnum_clusters(all_projects=all_projects, page=page)
    return json.dumps(result, indent=2, ensure_ascii=False, default=str)
