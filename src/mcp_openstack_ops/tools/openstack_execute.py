"""Tool implementation for openstack_execute."""

import asyncio
import json

from ..code_exec.catalog import readonly_api
from ..code_exec.runner import run_sandboxed
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def openstack_execute(code: str) -> str:
    """
    Run short Python to query OpenStack/Magnum/CAPI (read-only). Filter and
    aggregate in code, then print() only what you need, or set `result`.

    Read-only functions are predefined (find them with
    openstack_search_functions); call like get_port("id"). They return
    dicts/lists; failures return {"success": False, "error_type": ...}.
    Helpers: pick(rows,*fields), count_by(rows,key), get(obj,"a.b.0"), show(x).
    Preloaded: json re math statistics itertools Counter defaultdict
    datetime timedelta timezone.
    No imports/files/network/classes/with/match or _dunder attributes.
    Limits: 60s, 200 calls, 8000 chars of output.
    """
    try:
        logger.info(f"openstack_execute: {len(code)} chars")
        result = await asyncio.to_thread(run_sandboxed, code, readonly_api())
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        logger.error(f"openstack_execute failed: {e}")
        return f"Error: execution failed - {e!s}"
