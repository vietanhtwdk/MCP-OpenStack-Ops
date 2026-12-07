"""Tool implementation for get_magnum_nodegroups."""

import json

from ..functions import get_magnum_nodegroup as _get_magnum_nodegroup
from ..functions import list_magnum_nodegroups as _list_magnum_nodegroups
from ..mcp_main import READ_ONLY_TOOL, mcp
from ..paging import DEFAULT_PAGE_LIMIT, Page


@mcp.tool(annotations=READ_ONLY_TOOL)
async def get_magnum_nodegroups(cluster: str, nodegroup: str = "", limit: int = DEFAULT_PAGE_LIMIT,
                                marker: str = "", include_total_count: bool = False) -> str:
    """List the nodegroups of a Magnum cluster, or show one.

    The list gives each nodegroup's role, node counts, status and flavor.
    Showing one adds status_reason, labels and node addresses.

    Args:
        cluster: Cluster UUID or name
        nodegroup: Optional nodegroup UUID or name. When provided, show that
            nodegroup; otherwise list the cluster's nodegroups.
        limit: Most items to return (default 50, at most the server's LIST_MAX_LIMIT)
        marker: Pass next_marker from the previous page to read the next page
        include_total_count: Also return total_count, the number of all
            items; this lists the whole collection

    Returns:
        JSON string with the nodegroup, or one page of nodegroups with the
        page fields count, limit, has_next and next_marker (and total_count
        on request). Failures return success=false with error_type.
    """
    page = Page(limit, marker, include_total_count)
    if nodegroup:
        result = _get_magnum_nodegroup(cluster, nodegroup)
    else:
        result = _list_magnum_nodegroups(cluster, page=page)
    return json.dumps(result, indent=2, ensure_ascii=False, default=str)
