"""Tool implementation for openstack_execute (code mode)."""

import json

from ..code_exec.catalog import readonly_api
from ..code_exec.runner import run_sandboxed
from ..mcp_main import READ_ONLY_TOOL, mcp


@mcp.tool(annotations=READ_ONLY_TOOL)
async def openstack_execute(code: str) -> str:
    """Run short Python that queries OpenStack through the read-only tools.

    Filter and aggregate in code, then print() only what you need or set
    `result`. Every read tool (get_*, search_*) is predefined as a function;
    find names with openstack_search_functions and call them like
    get_network_ports(all_projects=True, limit=100). Calls return the tool's
    parsed JSON; a failing call raises, so wrap it in try/except when a miss
    is expected. Positional arguments follow the tool's parameter order.
    Helpers: pick(rows,*fields), count_by(rows,key), get(obj,"a.b.0"), show(x).
    Preloaded: json re math statistics itertools Counter defaultdict
    datetime timedelta timezone. No imports, files, network, classes, with,
    match or _dunder attributes. Nothing here can change a resource.
    Limits: MCP_CODE_TIMEOUT seconds, MCP_CODE_MAX_CALLS calls,
    MCP_CODE_MAX_OUTPUT characters of output.

    Args:
        code: Python source, at most 20000 characters

    Returns:
        JSON string with success, output (printed text), result, error (with
        the failing line), calls, elapsed_s, and truncated when cut.
    """
    result = await run_sandboxed(code, readonly_api())
    return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
