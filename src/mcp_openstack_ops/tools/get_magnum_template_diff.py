"""Tool implementation for get_magnum_template_diff."""

import json

from ..functions import diff_magnum_cluster_templates as _diff_magnum_cluster_templates
from ..mcp_main import READ_ONLY_TOOL, mcp


@mcp.tool(annotations=READ_ONLY_TOOL)
async def get_magnum_template_diff(template_a: str, template_b: str) -> str:
    """Compare two Magnum cluster templates.

    Shows which scalar fields differ and which labels exist on only one side
    or have different values. Use it to explain why two clusters behave
    differently.

    Args:
        template_a: First template UUID or name
        template_b: Second template UUID or name

    Returns:
        JSON string with identical, field_differences and label_differences,
        or success=false with error_type.
    """
    result = _diff_magnum_cluster_templates(template_a, template_b)
    return json.dumps(result, indent=2, ensure_ascii=False, default=str)
