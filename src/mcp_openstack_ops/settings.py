"""Numeric server settings read from the environment on every call."""

import os

DEFAULT_LIST_MAX_LIMIT = 100
DEFAULT_INSTANCE_FILTER_MAX_MATCHES = 100


def positive_int_setting(name: str, default: int) -> int:
    """Return a positive integer environment setting.

    An unset or empty variable gives ``default``. Any other value that is not
    a positive integer raises ValueError naming the variable, so a typo is
    reported instead of silently replaced.
    """
    raw = os.environ.get(name, '').strip()
    if not raw:
        return default
    if not raw.isdigit() or int(raw) < 1:
        raise ValueError(f'{name} must be a positive integer, got {raw!r}')
    return int(raw)


def list_max_limit() -> int:
    """Most items one call of a list tool with a limit parameter returns."""
    return positive_int_setting('LIST_MAX_LIMIT', DEFAULT_LIST_MAX_LIMIT)


def instance_filter_max_matches() -> int:
    """Most instances a filter-based set_instance call may act on."""
    return positive_int_setting('INSTANCE_FILTER_MAX_MATCHES',
                                DEFAULT_INSTANCE_FILTER_MAX_MATCHES)


DEFAULT_RALLY_REPORT_MAX_BYTES = 64 * 1024 * 1024


def rally_report_dir() -> str:
    """Directory of Rally task reports: RALLY_REPORT_DIR, or '' when unset.

    The Rally report tools are registered only when this is set at server
    start. The value is not checked here; the tools report a missing or
    unreadable directory when they are called.
    """
    return os.environ.get('RALLY_REPORT_DIR', '').strip()


def rally_report_max_bytes() -> int:
    """Largest Rally report file the Rally report tools read."""
    return positive_int_setting('RALLY_REPORT_MAX_BYTES',
                                DEFAULT_RALLY_REPORT_MAX_BYTES)


ENDPOINT_SOURCES = ('configured', 'catalog')
ENDPOINT_INTERFACES = ('public', 'internal', 'admin')


def endpoint_source() -> str:
    """Where service endpoints come from: OS_ENDPOINT_SOURCE.

    ``configured`` (the default) builds the compute, network, volume, image,
    placement and Heat URLs from OS_AUTH_HOST and the OS_*_PORT settings.
    ``catalog`` uses the Keystone service catalog for every service, for clouds
    that publish each service on its own host or URL path.
    """
    raw = os.environ.get('OS_ENDPOINT_SOURCE', '').strip().lower()
    if not raw:
        return 'configured'
    if raw not in ENDPOINT_SOURCES:
        raise ValueError(
            f"OS_ENDPOINT_SOURCE must be one of {', '.join(ENDPOINT_SOURCES)}, "
            f"got {raw!r}")
    return raw


def endpoint_interface() -> str:
    """Catalog interface used for endpoints not built from settings: OS_INTERFACE."""
    raw = os.environ.get('OS_INTERFACE', '').strip().lower()
    if not raw:
        return 'internal'
    if raw not in ENDPOINT_INTERFACES:
        raise ValueError(
            f"OS_INTERFACE must be one of {', '.join(ENDPOINT_INTERFACES)}, "
            f"got {raw!r}")
    return raw


DEFAULT_CAPI_NAMESPACE = 'magnum-system'


def capi_kubeconfig() -> str:
    """Kubeconfig of the Cluster API management cluster: CAPI_KUBECONFIG, or '' when unset.

    The CAPI tools that read the management cluster are registered only when
    this is set at server start. The default kubeconfig is never used, so the
    tools cannot read an unrelated cluster by accident. The path is not
    checked here; the tools report a missing file when they are called.
    """
    return os.environ.get('CAPI_KUBECONFIG', '').strip()


def capi_namespace() -> str:
    """Namespace holding Magnum's Cluster API objects: CAPI_NAMESPACE or magnum-system."""
    return os.environ.get('CAPI_NAMESPACE', '').strip() or DEFAULT_CAPI_NAMESPACE


TOOL_MODES = ('full', 'code')


def tool_mode() -> str:
    """Which tools the server registers: MCP_TOOL_MODE.

    ``full`` (the default) registers the usual tools. ``code`` registers only
    openstack_search_functions and openstack_execute, which reach the
    read-only tools from sandboxed Python and keep the tool schema small.
    """
    raw = os.environ.get('MCP_TOOL_MODE', '').strip().lower()
    if not raw:
        return 'full'
    if raw not in TOOL_MODES:
        raise ValueError(f"MCP_TOOL_MODE must be one of {', '.join(TOOL_MODES)}, got {raw!r}")
    return raw


DEFAULT_CODE_TIMEOUT = 60
DEFAULT_CODE_MAX_OUTPUT = 8000
DEFAULT_CODE_MAX_CALLS = 200
DEFAULT_CODE_MEMORY_MB = 512


def code_timeout() -> int:
    """Seconds one openstack_execute run may take: MCP_CODE_TIMEOUT."""
    return positive_int_setting('MCP_CODE_TIMEOUT', DEFAULT_CODE_TIMEOUT)


def code_max_output() -> int:
    """Characters of printed output or result openstack_execute returns: MCP_CODE_MAX_OUTPUT."""
    return positive_int_setting('MCP_CODE_MAX_OUTPUT', DEFAULT_CODE_MAX_OUTPUT)


def code_max_calls() -> int:
    """Tool calls one openstack_execute run may make: MCP_CODE_MAX_CALLS."""
    return positive_int_setting('MCP_CODE_MAX_CALLS', DEFAULT_CODE_MAX_CALLS)


def code_memory_mb() -> int:
    """Memory limit of the sandbox process in MB: MCP_CODE_MEMORY_MB."""
    return positive_int_setting('MCP_CODE_MEMORY_MB', DEFAULT_CODE_MEMORY_MB)
