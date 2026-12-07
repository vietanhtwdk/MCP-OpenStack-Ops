"""
Parent side of the openstack_execute sandbox.

Spawns sandbox_child.py in a separate process with an empty environment and
no site-packages, then serves its function-call requests from an allowlist
of read-only callables. The child never holds credentials or a connection.
"""

import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

CHILD_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sandbox_child.py')

DEFAULT_TIMEOUT = float(os.environ.get('MCP_CODE_TIMEOUT', '60'))
DEFAULT_MAX_OUTPUT = int(os.environ.get('MCP_CODE_MAX_OUTPUT', '8000'))
DEFAULT_MAX_CALLS = int(os.environ.get('MCP_CODE_MAX_CALLS', '200'))
DEFAULT_MEMORY_MB = int(os.environ.get('MCP_CODE_MEMORY_MB', '512'))


def _jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def run_sandboxed(
    code: str,
    api: dict[str, Callable[..., Any]],
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_output: int = DEFAULT_MAX_OUTPUT,
    max_calls: int = DEFAULT_MAX_CALLS,
    memory_mb: int = DEFAULT_MEMORY_MB,
) -> dict[str, Any]:
    """
    Run agent code with only `api` callable from it.

    Returns a compact dict: success, output (printed text), result (value of
    a `result` variable, if set), error, calls, truncated, elapsed_s.
    """
    started = time.monotonic()
    calls = 0
    timed_out = threading.Event()

    # Empty environment: the child must never see credentials. (Windows needs
    # SYSTEMROOT for the interpreter to start.)
    env = {k: v for k, v in os.environ.items() if os.name == 'nt' and k.upper() in ('SYSTEMROOT', 'WINDIR')}

    with tempfile.TemporaryDirectory(prefix='mcp-sandbox-') as workdir:
        proc = subprocess.Popen(  # noqa: S603 - fixed interpreter and script path
            [sys.executable, '-I', '-S', CHILD_PATH],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=env, cwd=workdir, text=True, bufsize=1,
        )

        def kill():
            timed_out.set()
            proc.kill()

        timer = threading.Timer(timeout, kill)
        timer.start()
        final: dict[str, Any] | None = None
        try:
            proc.stdin.write(json.dumps({'code': code, 'api': sorted(api), 'max_output': max_output,
                                         'memory_mb': memory_mb, 'cpu_seconds': int(timeout) + 5}) + '\n')
            proc.stdin.flush()

            while True:
                line = proc.stdout.readline()
                if not line:
                    break
                msg = json.loads(line)
                if msg.get('type') == 'result':
                    final = msg
                    break

                # type == 'call'
                name = msg.get('name')
                calls += 1
                if name not in api:
                    reply = {'ok': False, 'error': f'unknown function {name}'}
                elif calls > max_calls:
                    reply = {'ok': False, 'error': f'call limit exceeded ({max_calls})'}
                else:
                    try:
                        reply = {'ok': True, 'value': _jsonable(api[name](*msg.get('args', []), **msg.get('kwargs', {})))}
                    except Exception as e:  # noqa: BLE001 - surfaced to the agent code
                        reply = {'ok': False, 'error': f'{type(e).__name__}: {e}'}
                proc.stdin.write(json.dumps(reply) + '\n')
                proc.stdin.flush()
        except (BrokenPipeError, ValueError):
            pass
        finally:
            timer.cancel()
            try:
                proc.stdin.close()
            except OSError:
                pass
            if proc.poll() is None:
                proc.kill()
            proc.wait()

    elapsed = round(time.monotonic() - started, 2)
    if final is None:
        reason = f'timed out after {timeout:g}s' if timed_out.is_set() else 'sandbox process ended unexpectedly (memory/CPU limit?)'
        return {'success': False, 'error': reason, 'calls': calls, 'elapsed_s': elapsed}

    result = final.get('result')
    out: dict[str, Any] = {'success': bool(final.get('ok')), 'calls': calls, 'elapsed_s': elapsed}
    output = final.get('stdout', '')
    if output:
        out['output'] = output
    if final.get('error'):
        out['error'] = final['error']
    if final.get('truncated'):
        out['truncated'] = True
        out['note'] = f'output exceeded {max_output} chars and was cut - print less (filter/aggregate in code)'
    if result is not None:
        text = json.dumps(result, separators=(',', ':'), default=str, ensure_ascii=False)
        if len(text) > max_output:
            out['result'] = text[:max_output]
            out['truncated'] = True
            out['note'] = f'result exceeded {max_output} chars and was cut - return less'
        else:
            out['result'] = result
    return out
