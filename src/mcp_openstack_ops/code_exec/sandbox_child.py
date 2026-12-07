"""
Sandbox child process for openstack_execute.

Runs as `python -I -S sandbox_child.py` with an empty environment: no
site-packages, no credentials, no OpenStack connection. The only way it can
reach OpenStack is by asking the parent over stdin/stdout to call one of a
fixed list of read-only functions; the parent decides what is allowed.

Agent code is checked against an AST allowlist before it runs, executes
with a minimal builtins table, and only sees curated helper objects (never
real modules - e.g. `json` exposes `codecs`, which could open files).

This module must stay stdlib-only and import-safe: the parent imports it to
reuse validate_code().

Threat model: defends against accidental damage and prompt-injected code
from tool output. It is NOT a hardened boundary against a determined
attacker with arbitrary code execution rights.
"""

import ast
import collections
import datetime as _dt
import io
import itertools
import json
import math
import re
import statistics
import sys
import types

MAX_CODE_CHARS = 20000

BLOCKED_NAMES = frozenset({
    'eval', 'exec', 'compile', 'open', 'input', 'breakpoint', 'help',
    'getattr', 'setattr', 'delattr', 'globals', 'locals', 'vars', 'dir',
    'type', 'super', 'memoryview', 'classmethod', 'staticmethod', 'property',
})

# Attribute names that allow escaping a restricted namespace even though they
# don't start with an underscore (frame/code introspection, str.format
# traversal like "{0.__class__}".format(x)).
BLOCKED_ATTRS = frozenset({
    'format', 'format_map', 'mro',
    'gi_frame', 'gi_code', 'gi_yieldfrom', 'cr_frame', 'cr_code', 'cr_await',
    'ag_frame', 'ag_code', 'f_globals', 'f_locals', 'f_builtins', 'f_back',
    'f_code', 'tb_frame', 'tb_next', 'co_code', 'co_consts', 'with_traceback',
})


class SandboxViolation(Exception):
    """Agent code uses a construct the sandbox does not allow."""


def validate_code(code: str) -> ast.Module:
    """Parse code and reject anything outside the allowlist."""
    if len(code) > MAX_CODE_CHARS:
        raise SandboxViolation(f'code too long ({len(code)} > {MAX_CODE_CHARS} chars)')
    try:
        tree = ast.parse(code, mode='exec')
    except SyntaxError as e:
        raise SandboxViolation(f'syntax error: line {e.lineno}: {e.msg}') from e

    for node in ast.walk(tree):
        line = getattr(node, 'lineno', '?')
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            raise SandboxViolation(
                f'line {line}: imports are not allowed (json, re, math, statistics, itertools, '
                'Counter, defaultdict, datetime, timedelta, timezone are preloaded)')
        # ast.Match: class patterns look attributes up by *string*
        # (case object(__class__=c)), which the Attribute check can't see.
        if isinstance(node, (ast.ClassDef, ast.With, ast.AsyncWith, ast.AsyncFunctionDef,
                             ast.AsyncFor, ast.Await, ast.Match)):
            raise SandboxViolation(f'line {line}: {type(node).__name__} is not allowed')
        if isinstance(node, ast.Name) and (node.id.startswith('__') or node.id in BLOCKED_NAMES):
            raise SandboxViolation(f'line {line}: name "{node.id}" is not allowed')
        if isinstance(node, ast.Attribute) and (node.attr.startswith('_') or node.attr in BLOCKED_ATTRS):
            raise SandboxViolation(f'line {line}: attribute ".{node.attr}" is not allowed')
    return tree


# --------------------------------------------------------------------------
# Namespace
# --------------------------------------------------------------------------

def _ns(**kwargs):
    return types.SimpleNamespace(**kwargs)


def _get(obj, path, default=None):
    """get(obj, "a.b.0.c") - safe nested lookup through dicts and lists."""
    for part in str(path).split('.'):
        if isinstance(obj, dict):
            if part not in obj:
                return default
            obj = obj[part]
        elif isinstance(obj, (list, tuple)):
            try:
                obj = obj[int(part)]
            except (ValueError, IndexError):
                return default
        else:
            return default
    return obj


def _pick(rows, *fields):
    """pick(rows, "id", "a.b") -> list of dicts holding only those fields."""
    return [{f: _get(r, f) for f in fields} for r in (rows or [])]


def _count_by(rows, key):
    """count_by(rows, "status") -> {value: count}."""
    counts = {}
    for r in rows or []:
        v = _get(r, key)
        counts[v] = counts.get(v, 0) + 1
    return counts


def _safe_builtins(print_fn):
    names = [
        'len', 'sum', 'min', 'max', 'sorted', 'reversed', 'enumerate', 'range', 'zip', 'map',
        'filter', 'any', 'all', 'abs', 'round', 'divmod', 'str', 'int', 'float', 'bool', 'list',
        'dict', 'set', 'frozenset', 'tuple', 'isinstance', 'repr', 'slice', 'iter', 'next',
        'callable', 'Exception', 'ValueError', 'KeyError', 'TypeError', 'IndexError',
        'ZeroDivisionError', 'AttributeError', 'StopIteration', 'ArithmeticError', 'LookupError',
    ]
    import builtins
    table = {n: getattr(builtins, n) for n in names}
    table.update({'True': True, 'False': False, 'None': None, 'print': print_fn})
    return table


def _jsonable(value):
    return json.loads(json.dumps(value, default=str))


class _OutputLimit(Exception):
    pass


def _apply_limits(memory_mb: int, cpu_seconds: int) -> None:
    """Self-imposed resource limits (POSIX). Done here, not via the parent's
    preexec_fn, which is unsafe when the parent is multi-threaded."""
    try:
        import resource
    except ImportError:  # Windows: the parent's wall-clock timeout still applies
        return
    for res, soft in (
        (resource.RLIMIT_CPU, cpu_seconds),
        (resource.RLIMIT_AS, memory_mb * 1024 * 1024),
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_FSIZE, 0),
    ):
        try:
            resource.setrlimit(res, (soft, soft))
        except (ValueError, OSError):
            pass


def main() -> None:
    proto_out = sys.stdout
    proto_in = sys.stdin
    sys.stdout = io.StringIO()  # stray writes must not corrupt the protocol
    sys.setrecursionlimit(400)

    def send(msg):
        proto_out.write(json.dumps(msg, default=str) + '\n')
        proto_out.flush()

    req = json.loads(proto_in.readline())
    _apply_limits(int(req.get('memory_mb', 512)), int(req.get('cpu_seconds', 65)))
    max_output = int(req.get('max_output', 8000))

    try:
        tree = validate_code(req['code'])
    except SandboxViolation as e:
        send({'type': 'result', 'ok': False, 'error': str(e), 'stdout': ''})
        return

    out = io.StringIO()
    truncated = False

    def _print(*args, sep=' ', end='\n'):
        out.write(sep.join(str(a) for a in args) + end)
        if out.tell() > max_output:
            raise _OutputLimit()

    def rpc(name):
        def call(*args, **kwargs):
            send({'type': 'call', 'name': name, 'args': list(args), 'kwargs': kwargs})
            reply = json.loads(proto_in.readline())
            if not reply.get('ok'):
                raise RuntimeError(reply.get('error', 'call failed'))
            return reply['value']
        return call

    def show(x):
        _print(json.dumps(x, separators=(',', ':'), default=str, ensure_ascii=False))

    g = {'__builtins__': _safe_builtins(_print)}
    g.update({name: rpc(name) for name in req.get('api', [])})
    g.update({
        'pick': _pick, 'count_by': _count_by, 'get': _get, 'show': show,
        'json': _ns(dumps=json.dumps, loads=json.loads),
        're': _ns(compile=re.compile, search=re.search, match=re.match, fullmatch=re.fullmatch,
                  findall=re.findall, sub=re.sub, split=re.split, IGNORECASE=re.IGNORECASE),
        'math': _ns(**{n: getattr(math, n) for n in ('floor', 'ceil', 'sqrt', 'log', 'log2', 'log10',
                                                      'pow', 'fabs', 'isclose', 'pi', 'e', 'inf')}),
        'statistics': _ns(mean=statistics.mean, median=statistics.median, pstdev=statistics.pstdev,
                          stdev=statistics.stdev, mode=statistics.mode, quantiles=statistics.quantiles),
        'itertools': _ns(chain=itertools.chain, groupby=itertools.groupby, islice=itertools.islice,
                         product=itertools.product, combinations=itertools.combinations,
                         zip_longest=itertools.zip_longest, accumulate=itertools.accumulate),
        'Counter': collections.Counter, 'defaultdict': collections.defaultdict,
        'datetime': _dt.datetime, 'timedelta': _dt.timedelta, 'timezone': _dt.timezone,
    })

    try:
        exec(compile(tree, '<agent>', 'exec'), g)  # noqa: S102 - validated, restricted namespace
        ok, error = True, None
    except _OutputLimit:
        ok, error, truncated = True, None, True
    except Exception as e:
        line = getattr(e, 'lineno', None)
        tb = e.__traceback__
        while tb is not None and tb.tb_next is not None:
            tb = tb.tb_next
        line = line or (tb.tb_lineno if tb else None)
        ok, error = False, f'line {line}: {type(e).__name__}: {e}'

    result = g.get('result')
    try:
        result = _jsonable(result) if result is not None else None
    except Exception:
        result = repr(result)
    send({'type': 'result', 'ok': ok, 'error': error, 'stdout': out.getvalue(),
          'result': result, 'truncated': truncated})


if __name__ == '__main__':
    main()
