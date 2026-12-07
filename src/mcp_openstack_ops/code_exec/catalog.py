"""
Read-only function allowlist and search for the code-execution tools.

The allowlist is the set of registered tools that carry readOnlyHint (the
get_* and search_* tools), captured by capture_read_tools() before code mode
hides them from the client. set_* tools never enter it, whatever
ALLOW_MODIFY_OPERATIONS says: code mode is read-only by construction.
"""

import json
from collections.abc import Awaitable, Callable
from typing import Any

MAX_MATCHES = 30

_read_tools: dict[str, Any] = {}


def _is_read_only(tool: Any) -> bool:
    annotations = tool.annotations
    if annotations is None:
        return False
    hint = getattr(annotations, 'read_only_hint', None)
    if hint is None:
        hint = getattr(annotations, 'readOnlyHint', None)
    return hint is True


def capture_read_tools(tools: list[Any]) -> list[str]:
    """Remember the read-only tools among ``tools``; return their names."""
    _read_tools.clear()
    _read_tools.update({tool.name: tool for tool in tools if _is_read_only(tool)})
    return sorted(_read_tools)


def _decode(result: Any) -> Any:
    """Turn a ToolResult into the JSON value the tool returned."""
    text = ''.join(getattr(block, 'text', '') for block in result.content)
    try:
        return json.loads(text)
    except ValueError:
        return text


def _callable(tool: Any) -> Callable[..., Awaitable[Any]]:
    names = list(tool.parameters.get('properties', {}))

    async def call(*args: Any, **kwargs: Any) -> Any:
        if len(args) > len(names):
            raise TypeError(f'{tool.name}() takes at most {len(names)} arguments ({", ".join(names)})')
        arguments = dict(zip(names, args, strict=False))
        clash = arguments.keys() & kwargs.keys()
        if clash:
            raise TypeError(f'{tool.name}() got multiple values for {", ".join(sorted(clash))}')
        arguments.update(kwargs)
        return _decode(await tool.run(arguments))

    return call


def readonly_api() -> dict[str, Callable[..., Awaitable[Any]]]:
    """name -> async callable for every captured read-only tool."""
    return {name: _callable(tool) for name, tool in _read_tools.items()}


def _signature(tool: Any) -> str:
    properties = tool.parameters.get('properties', {})
    required = set(tool.parameters.get('required', []))
    parts = []
    for name, schema in properties.items():
        if name in required:
            parts.append(name)
        else:
            parts.append(f'{name}={schema.get("default")!r}')
    return '(' + ', '.join(parts) + ')'


def _first_line(tool: Any) -> str:
    return (tool.description or '').strip().split('\n', 1)[0].strip()


def search_functions(query: str = '') -> dict[str, Any]:
    """
    Find callable functions.

    - empty query: every function name (no docs - cheap overview)
    - exact function name: full description and signature
    - otherwise: functions whose name or summary contains every query word
    """
    tools = _read_tools
    q = query.strip().lower()

    if not q:
        return {'count': len(tools), 'functions': sorted(tools),
                'hint': 'search with a keyword (e.g. "port", "magnum") or an exact name for full docs'}

    if q in tools:
        tool = tools[q]
        return {'name': q, 'signature': _signature(tool), 'doc': (tool.description or '').strip()}

    words = q.replace('_', ' ').split()
    matches = []
    for name in sorted(tools):
        haystack = (name.replace('_', ' ') + ' ' + _first_line(tools[name])).lower()
        if all(w in haystack for w in words):
            matches.append({'name': name, 'signature': _signature(tools[name]), 'summary': _first_line(tools[name])})

    result: dict[str, Any] = {'count': len(matches), 'matches': matches[:MAX_MATCHES]}
    if len(matches) > MAX_MATCHES:
        result['note'] = f'{len(matches)} matches, showing {MAX_MATCHES} - narrow the query'
    if not matches:
        result['hint'] = 'no match - try a single broader word, or an empty query to list all names'
    return result
