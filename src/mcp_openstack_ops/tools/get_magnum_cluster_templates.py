"""Tool implementation for get_magnum_cluster_templates."""

import json

from ..functions import get_magnum_cluster_template as _get_magnum_cluster_template
from ..functions import list_magnum_cluster_templates as _list_magnum_cluster_templates
from ..mcp_main import READ_ONLY_TOOL, mcp
from ..paging import DEFAULT_PAGE_LIMIT, Page


@mcp.tool(annotations=READ_ONLY_TOOL)
async def get_magnum_cluster_templates(template: str = "", limit: int = DEFAULT_PAGE_LIMIT, marker: str = "",
                                       include_total_count: bool = False) -> str:
    """List Magnum cluster templates, or show one including its labels.

    The list is a summary (COE, image, flavors, network). Showing one
    template returns every setting and its labels. Compare two templates
    with get_magnum_template_diff.

    Args:
        template: Optional template UUID or name. When provided, show that
            template; otherwise list templates.
        limit: Most items to return (default 50, at most the server's LIST_MAX_LIMIT)
        marker: Pass next_marker from the previous page to read the next page
        include_total_count: Also return total_count, the number of all
            items; this lists the whole collection

    Returns:
        JSON string with the template, or one page of templates with the page
        fields count, limit, has_next and next_marker (and total_count on
        request). Failures return success=false with error_type.
    """
    page = Page(limit, marker, include_total_count)
    if template:
        result = _get_magnum_cluster_template(template)
    else:
        result = _list_magnum_cluster_templates(page=page)
    return json.dumps(result, indent=2, ensure_ascii=False, default=str)
