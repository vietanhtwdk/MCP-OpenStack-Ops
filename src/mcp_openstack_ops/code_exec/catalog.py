"""
Read-only function allowlist and search for the code-execution tools.

Only functions whose names start with a read prefix are exposed to sandboxed
code. set_*/create_*/etc. are never included, regardless of
ALLOW_MODIFY_OPERATIONS - code mode is read-only by construction.
"""

import inspect
from collections.abc import Callable
from typing import Any

READ_PREFIXES = ('get_', 'list_', 'search_', 'diff_', 'map_')
MAX_MATCHES = 30


def readonly_api() -> dict[str, Callable[..., Any]]:
    """name -> callable for every read-only function re-exported by functions.py."""
    from .. import functions

    api = {}
    for name in functions.__all__:
        fn = getattr(functions, name, None)
        if name.startswith(READ_PREFIXES) and callable(fn):
            api[name] = fn
    return api


def _signature(fn: Callable[..., Any]) -> str:
    try:
        return str(inspect.signature(fn)).replace(' | None', '?').replace('typing.', '')
    except (TypeError, ValueError):
        return '(...)'


def _first_line(fn: Callable[..., Any]) -> str:
    doc = inspect.getdoc(fn) or ''
    return doc.strip().split('\n', 1)[0].strip()


def search_functions(query: str = '', api: dict[str, Callable[..., Any]] | None = None) -> dict[str, Any]:
    """
    Find callable functions.

    - empty query: every function name (no docs - cheap overview)
    - exact function name: full docstring and signature
    - otherwise: functions whose name or summary contains every query word
    """
    api = api if api is not None else readonly_api()
    q = query.strip().lower()

    if not q:
        return {'count': len(api), 'functions': sorted(api),
                'hint': 'search with a keyword (e.g. "port", "magnum") or an exact name for full docs'}

    if q in api:
        fn = api[q]
        return {'name': q, 'signature': _signature(fn), 'doc': inspect.getdoc(fn) or ''}

    words = q.replace('_', ' ').split()
    matches = []
    for name in sorted(api):
        haystack = (name.replace('_', ' ') + ' ' + _first_line(api[name])).lower()
        if all(w in haystack for w in words):
            matches.append({'name': name, 'signature': _signature(api[name]), 'summary': _first_line(api[name])})

    result: dict[str, Any] = {'count': len(matches), 'matches': matches[:MAX_MATCHES]}
    if len(matches) > MAX_MATCHES:
        result['note'] = f'{len(matches)} matches, showing {MAX_MATCHES} - narrow the query'
    if not matches:
        result['hint'] = 'no match - try a single broader word, or an empty query to list all names'
    return result
