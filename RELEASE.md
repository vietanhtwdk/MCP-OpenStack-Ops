# Release Notes

## 2026-12-08 Token Optimization: Code Mode

- All tools now return compact JSON (about 26-34% fewer output tokens).
- New `MCP_TOOL_MODE=code` registers only `openstack_search_functions` and
  `openstack_execute`: tool-schema context drops from about 18.8k to about
  0.4k tokens, and the agent filters/aggregates results in code instead of
  receiving them whole.
- `openstack_execute` runs agent Python in a separate, credential-less
  process (AST allowlist, curated helpers, CPU/memory/time/call/output
  limits) against read-only functions only. `set_*` functions are never
  exposed. See "Code Mode" in the README for the safety model.
- Default mode stays `full` (every tool, plus the two code tools).

## 2026-12-07 Magnum and CAPI Visibility, Octavia Fixes

### Bug Fixes

- `get_load_balancer_details`: pools were fetched with an unsupported
  `listener_id` filter (HTTP 400), so no details came back at all. Pools are
  now matched to listeners via the load balancer's pools, and a failing
  sub-call returns partial results with a `warnings` list.
- Listener queries used a filter kwarg the SDK silently ignores, so every
  load balancer's listeners were returned; they are now filtered by load
  balancer.
- `get_load_balancer_amphorae` / `get_amphora_by_id`: output now includes the
  parent load balancer's provisioning and operating status.
- Timestamps: an absent value (e.g. an unfinished action's `finish_time`) was
  reported as the current time; it is now `null`.
- `get_heat_stacks`: new `all_projects` option. Magnum clusters using the CAPI
  driver create no Heat stacks, so an empty result is expected for them.

### New Tools

- **Magnum (COE)**, read-only: `list_magnum_clusters` (status, status_reason,
  health_status and per-node health reasons), `get_magnum_cluster` (adds label
  provenance versus the template and a nodegroup summary),
  `list_magnum_cluster_templates`, `get_magnum_cluster_template`,
  `diff_magnum_cluster_templates`, `list_magnum_nodegroups`,
  `get_magnum_nodegroup`.
- **CAPI management cluster**, read-only: `list_capi_clusters`,
  `get_capi_cluster` (Cluster, OpenStackCluster, KubeadmControlPlane and
  Machines with conditions and failure reasons), `get_capi_controller_health`
  (CAPI/CAPO controller deployments and pods), and
  `map_magnum_to_capi_cluster` (Magnum UUID/name <-> CAPI cluster name).

### Configuration

- The CAPI tools need `CAPI_KUBECONFIG` (optional: `CAPI_KUBE_CONTEXT`,
  `CAPI_NAMESPACE`, `CAPI_CONTROLLER_NAMESPACES`). The default kubeconfig is
  never used. Adds the `kubernetes` client dependency.

### Verification

Magnum and Octavia changes were checked against a live cluster. The CAPI tools
were checked against a throwaway local Kubernetes cluster with stub CRDs
(including both `v1beta1` and `v1beta2` API groups and failing
machines/controllers), not against a real CAPI management cluster. Test suite:
17 passed.

## 2026-10-09 Cross-Project Visibility and Debugging Tools

Six commits adding opt-in cross-project (admin-scoped) visibility, fixing
several pre-existing read-only bugs found while testing it, and adding a
large set of get-by-id/list lookup tools for debugging.

### Cross-Project Visibility

- Added `OS_ALLOW_ALL_PROJECTS` opt-in env var (default: disabled, preserves
  existing per-project isolation). When enabled, an admin-scoped token can
  see instances, volumes, snapshots, heat stacks, networks, security
  groups, floating IPs, routers, load balancers, projects, and users across
  every project instead of just its own.
- New `get_flavor_list` tool, previously only reachable through the
  modify-gated `set_flavor` tool.

### Bug Fixes

- `get_quota`: compute/volume usage counts were silently wrong for any
  project other than the token's own - Nova/Cinder ignore a bare
  `project_id` filter unless `all_projects`/`all_tenants` is also set.
- `get_server_volumes`: server lookup wasn't project-aware, so it always
  returned empty for instances outside the token's own project.
- `get_project_details`: now accepts a project ID directly instead of only
  a name; instance/volume/snapshot counts for other projects were
  previously always 0 for the same reason as `get_quota`.
- `get_role_assignments` / `get_user_list` / `get_project_details`:
  Keystone role assignments were fetched without `include_names`, so
  `user_name`/`role_name` were permanently `"N/A"`.
- Octavia: every list/show function read a non-existent `.admin_state_up`
  attribute on SDK resources (the SDK exposes `is_admin_state_up`), which
  crashed `get_load_balancer_list` and related tools entirely.
- Octavia: `get_load_balancer_listeners` read a non-existent
  `loadbalancer_id` attribute, crashing it entirely.
- Heat: the orchestration endpoint was built before authentication, so it
  could never include the project ID Heat's v1 API requires in the URL
  path - every call 404'd.
- `get_instance_details`/`get_instance`: Nova's bulk server list never
  includes `fault` (only a single resource GET does), so it was always
  null for ERROR instances.
- `get_server_events`: resolved its target via an unscoped list-and-filter
  search, so it reported "not found" for an instance in a different
  project.
- `get_hypervisor_details`: the two capacity summaries report different
  hypervisor counts because Nova's statistics API excludes hypervisors
  with a disabled compute service - this is now labeled instead of left
  unexplained.
- `get_instance_by_name`/`get_instance_details`: `host` read a
  non-existent attribute (always null); fixed to the real field.
- `get_network_details`: docstring claimed it returned port information;
  it never did.

### New Debugging Tools

Three priority tiers of admin-scoped get-by-id/list tools, all returning
both a resource's project ID and project name, distinguishing a genuinely
missing resource (`not_found`) from one blocked by permissions/scope
(`forbidden_or_scope`), and using dual UTC/local timestamps where
applicable:

- **Priority 1**: `get_port`, `list_ports`, `get_instance_action`, plus the
  `fault`/`deleted`/`all_projects` additions to instance lookup and the
  `get_server_events` fix above.
- **Priority 2**: `get_volume`, a lightweight `get_project` (id/name/
  description/enabled only, no role assignments), `list_network_rbac`.
- **Priority 3**: 25 additional lookups spanning Neutron (`get_network`,
  `get_subnet` with IP pool usage, `get_router`, `get_security_group`,
  `get_floating_ip`, `list_network_agents`), Nova (`get_flavor`,
  `get_server_group`, `get_hypervisor`, `list_migrations`, `get_keypair`),
  Cinder (`get_volume_snapshot`, `get_volume_type`, `get_storage_pools`,
  `list_volume_attachments`), Glance (`get_image`), Keystone (`get_user`,
  `get_role`), a new Placement service module (`get_allocations`,
  `get_resource_provider`), Heat (`get_heat_stack`), and Octavia
  (`get_listener_by_id`, `get_pool_by_id`, `get_member_by_id`,
  `get_amphora_by_id`).

New shared helpers in `services/common.py`: `dual_timestamp`,
`classify_openstack_error`, `resolve_project_name`.

### Repository Cleanup

- Removed a Windows-invalid filename from `img/` (a literal
  `:Zone.Identifier` suffix from a browser download) that broke cloning
  the repository on Windows.

### Verification

All changes verified against a live OpenStack cluster before each commit
(one exception noted individually: `get_heat_stack`, where the test
environment's Heat service wasn't deployed). Full test suite:

```text
8 passed
```

## 2026-05-26 Local Update

This local update focuses on read-only MCP information paths for OpenStack. No
`set_*`, create, update, delete, or other mutating tool paths were intentionally
changed.

### Local Startup Refactor

- Added `src/mcp_openstack_ops/config.py` for typed runtime configuration from
  CLI arguments and environment variables.
- Simplified MCP startup logging/auth/transport setup in
  `src/mcp_openstack_ops/mcp_main.py`.
- Changed repository-level `main.py` so `uv run python main.py` launches the
  real MCP server instead of the placeholder command.
- Removed noisy import-time info logging from the MCP server module.
- Adjusted `handle_operation_result` so non-dict results return as plain
  strings instead of being JSON-encoded unexpectedly.

### Refactor Safety Rule

- Added a project instruction in `.github/copilot-instructions.md`:
  future refactors should target read-only information paths first
  (`get_*`, `search_*`, monitoring, status, list/detail/query code).
- Mutating paths such as `set_*`, create, update, delete, attach, detach,
  failover, backup, restore, migration, and quota-changing code must not be
  touched unless explicitly requested.

### Identity Role Assignment Fix

Fixed a parser crash in `get_role_assignments` and related identity queries.

- Added safe Keystone role-assignment parsing for:
  - user-to-project assignments
  - group-to-project assignments
  - domain-scoped assignments
  - system-scoped assignments
- `get_role_assignments()` now preserves group assignments instead of crashing
  when `assignment.user` is absent.
- Per-entry parsing failures are skipped with warnings, so one malformed
  assignment no longer discards the full response.
- Removed dummy fallback records from `get_role_assignments()` and
  `get_user_list()`.
- `get_user_list()` now resolves users from project group assignments through
  Keystone `group_users()`.
- Added focused tests in `tests/test_identity_role_assignments.py`.

Live read-only check with `OS_PROJECT_NAME=nmaa`:

| Check | Result |
|---|---:|
| Users returned | 4 |
| Role assignments returned | 29 |
| Assignments in current project | 3 |
| Group assignment entries parsed | 1 |

Current project role assignment names resolved from Keystone:

| Actor Type | Name | Project | Role |
|---|---|---|---|
| user | admin | nmaa | admin |
| user | hoangnv | nmaa | member |
| group | hehe | nmaa | member |

### Hypervisor Capacity Fix

Fixed `get_hypervisor_details` returning fake zero values for per-node CPU,
RAM, disk, and running VM fields.

- Pins Nova hypervisor capacity calls to microversion `2.87`, where per-node
  capacity fields are still available.
- Reads the OpenStack SDK field aliases used for Nova capacity fields:
  - `memory_size` / `memory_used`
  - `local_disk_size` / `local_disk_used`
  - `vcpus`, `vcpus_used`, `running_vms`
- Missing capacity values now return `None` and list the missing fields instead
  of silently returning `0`.
- Adds uptime and load-average parsing from Nova hypervisor uptime text.
- Uses a read-only Nova `2.88` enrichment call for uptime/load data when the
  `2.87` capacity response does not include uptime.
- Added focused tests in `tests/test_hypervisor_details.py`.

Live read-only hypervisor check:

| Metric | Value |
|---|---:|
| Hypervisors | 3 |
| vCPUs total | 96 |
| vCPUs used | 36 |
| RAM total MB | 322,093 |
| RAM used MB | 62,976 |
| Local disk GB | 282 |
| Local disk used GB | 120 |
| Running VMs | 6 |

### Validation

Commands run locally:

```powershell
uv run python -m compileall src tests
uv run --extra dev python -m pytest tests\test_identity_role_assignments.py
uv run --extra dev python -m pytest tests\test_hypervisor_details.py tests\test_identity_role_assignments.py
```

Latest combined result:

```text
8 passed
```

### Operational Notes

- Local `.env` was created for testing and set to `OS_PROJECT_NAME=nmaa`.
- `ALLOW_MODIFY_OPERATIONS=false` remained enabled for all live checks.
- HTTPS connectivity works, but `OS_CACERT` is not configured, so the current
  connection code disables certificate verification and logs a warning. Configure
  `OS_CACERT` before using this against production environments.
- The upstream repository contains a Windows-invalid
  `img/screenshot-claude-desktop.png:Zone.Identifier` path, so Git status may be
  noisy on Windows even though the working files are usable.
