"""Tool implementation for diff_magnum_cluster_templates."""

import json

from ..functions import diff_magnum_cluster_templates as _diff_magnum_cluster_templates
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def diff_magnum_cluster_templates(template_a: str, template_b: str) -> str:
    """
    Compare two Magnum cluster templates: which fields differ, and which
    labels exist on only one side or have different values.

    Use to find what changed between template versions (e.g. a Kubernetes
    version upgrade template vs the current one).

    Args:
        template_a: First template UUID or name
        template_b: Second template UUID or name

    Returns:
        Field and label differences in JSON format.
    """
    try:
        logger.info(f"Diffing Magnum cluster templates: {template_a} vs {template_b}")
        result = _diff_magnum_cluster_templates(template_a, template_b)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to diff Magnum cluster templates - {e!s}"
        logger.error(error_msg)
        return error_msg
