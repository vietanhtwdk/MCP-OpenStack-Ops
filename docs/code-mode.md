**English** | [Korean](code-mode.ko.md)

# Code mode (token optimization)

Every registered MCP tool puts its schema into the model's context at the start
of each session. With about 80 read and write tools that is roughly 18,000
tokens before any work starts, and every result is returned in full even when
only two fields matter.

Code mode registers two tools instead, about 400 tokens of schema:

| Tool | Purpose |
| --- | --- |
| `openstack_search_functions` | Finds callable functions. A keyword returns matching names with signatures, an exact name returns the full documentation, an empty query returns every name |
| `openstack_execute` | Runs short Python in which every read-only tool is a predefined function. The code filters and aggregates, then `print()`s only the answer or sets `result` |

```python
# what the agent sends to openstack_execute
ports = get_network_ports(all_projects=True, limit=100)["ports"]
show(count_by(ports, "project_name"))
show(pick([p for p in ports if p["status"] != "ACTIVE"], "id", "status"))
```

Only the printed output comes back, not every port.

## Turning it on

Set `MCP_TOOL_MODE=code` in the server's environment, for example
`claude mcp add -e MCP_TOOL_MODE=code ...` for Claude Code, or in the server's
`env` block for Claude Desktop, then restart the client. The value is read at
server start. `full` (the default) registers the usual tools and no code tools.

Code mode is read-only. To also change resources, register a second server
entry in `full` mode with `ALLOW_MODIFY_OPERATIONS=true`.

## What the code can call

- Every registered tool with the read-only hint, that is, every `get_*` and
  `search_*` tool, including `get_capi_*` when `CAPI_KUBECONFIG` is set. They
  take the same arguments as the tools, by keyword or in the tool's parameter
  order, and return the tool's parsed JSON. Paging works as usual: pass
  `limit` and `marker`.
- A call that fails raises an exception with the tool's error text; wrap it in
  `try`/`except` when a miss is expected.
- Helpers: `pick(rows, *fields)`, `count_by(rows, key)`, `get(obj, "a.b.0")`
  and `show(x)`. Preloaded: `json`, `re`, `math`, `statistics`, `itertools`,
  `Counter`, `defaultdict`, `datetime`, `timedelta`, `timezone`.
- Not available: imports, files, network, classes, `with`, `match`, `eval`,
  `exec`, `getattr`-style builtins, and names or attributes starting with `_`.

## Settings

| Variable | Meaning | Default |
| --- | --- | --- |
| `MCP_TOOL_MODE` | `full` or `code` | `full` |
| `MCP_CODE_TIMEOUT` | Seconds one run may take, including its tool calls | `60` |
| `MCP_CODE_MAX_CALLS` | Tool calls one run may make | `200` |
| `MCP_CODE_MAX_OUTPUT` | Characters of printed output or result returned | `8000` |
| `MCP_CODE_MEMORY_MB` | Memory limit of the sandbox process (POSIX) | `512` |

All numbers are positive integers. An invalid `MCP_TOOL_MODE` stops the server
at start; an invalid number fails the run that reads it.

## Safety model

- **Read-only by construction.** Only tools with the read-only hint are
  reachable. `set_*` tools are never exposed, whatever `ALLOW_MODIFY_OPERATIONS`
  says.
- **No credentials in the sandbox.** The code runs in a separate Python process
  with an empty environment and no site-packages. It holds no credentials and
  no OpenStack connection; it only asks the server to call an allowed tool.
  Each call runs in the caller's own request, so per-user credentials in
  [multi-user mode](multi-user-guide.md) and `all_projects` limits apply
  exactly as for a direct call.
- **Checked before it runs.** The code is parsed and rejected if it uses a
  construct outside the allowlist. The helper modules are curated objects, not
  the real modules.
- **Limits.** Wall-clock timeout, CPU and memory limits (POSIX only), a call
  budget and an output cap.

This protects against accidental damage and against code injected through
tool output. It is not a hardened boundary against someone who is allowed to
run arbitrary code: do not expose `openstack_execute` to untrusted users.
