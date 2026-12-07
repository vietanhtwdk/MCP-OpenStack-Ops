"""
Parent side of the openstack_execute sandbox.

Spawns sandbox_child.py in a separate process with an empty environment and
no site-packages, then serves its function-call requests from an allowlist
of read-only async callables. The child never holds credentials or a
connection. The protocol loop runs in the caller's event loop and task, so
request-scoped state (multi-user credentials) reaches every call.
"""

import asyncio
import json
import os
import sys
import tempfile
import time
from collections.abc import Awaitable, Callable
from typing import Any

from .. import settings

CHILD_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sandbox_child.py')
# The child's final line carries its whole result, which can be large.
STREAM_LIMIT = 64 * 1024 * 1024
MAX_ERROR_CHARS = 500


def _reply_value(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


async def run_sandboxed(
    code: str,
    api: dict[str, Callable[..., Awaitable[Any]]],
    *,
    timeout: float | None = None,
    max_output: int | None = None,
    max_calls: int | None = None,
    memory_mb: int | None = None,
) -> dict[str, Any]:
    """
    Run agent code with only `api` callable from it.

    Returns a compact dict: success, output (printed text), result (value of
    a `result` variable, if set), error, calls, truncated, elapsed_s.
    """
    timeout = settings.code_timeout() if timeout is None else timeout
    max_output = settings.code_max_output() if max_output is None else max_output
    max_calls = settings.code_max_calls() if max_calls is None else max_calls
    memory_mb = settings.code_memory_mb() if memory_mb is None else memory_mb

    started = time.monotonic()
    calls = 0
    timed_out = False
    final: dict[str, Any] | None = None

    # Empty environment: the child must never see credentials. (Windows needs
    # SYSTEMROOT for the interpreter to start.)
    env = {k: v for k, v in os.environ.items() if os.name == 'nt' and k.upper() in ('SYSTEMROOT', 'WINDIR')}

    with tempfile.TemporaryDirectory(prefix='mcp-sandbox-') as workdir:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, '-I', '-S', CHILD_PATH,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, env=env, cwd=workdir, limit=STREAM_LIMIT,
        )

        async def send(message: dict[str, Any]) -> None:
            proc.stdin.write((json.dumps(message) + '\n').encode())
            await proc.stdin.drain()

        async def serve() -> dict[str, Any] | None:
            nonlocal calls
            await send({'code': code, 'api': sorted(api), 'max_output': max_output,
                        'memory_mb': memory_mb, 'cpu_seconds': int(timeout) + 5})
            while True:
                line = await proc.stdout.readline()
                if not line:
                    return None
                msg = json.loads(line)
                if msg.get('type') == 'result':
                    return msg

                name = msg.get('name')
                calls += 1
                if name not in api:
                    reply = {'ok': False, 'error': f'unknown function {name}'}
                elif calls > max_calls:
                    reply = {'ok': False, 'error': f'call limit exceeded ({max_calls})'}
                else:
                    try:
                        value = await api[name](*msg.get('args', []), **msg.get('kwargs', {}))
                        reply = {'ok': True, 'value': _reply_value(value)}
                    except Exception as e:
                        reply = {'ok': False, 'error': f'{type(e).__name__}: {e}'[:MAX_ERROR_CHARS]}
                await send(reply)

        try:
            final = await asyncio.wait_for(serve(), timeout)
        except TimeoutError:
            timed_out = True
        except (BrokenPipeError, ConnectionResetError, ValueError):
            pass
        finally:
            if proc.returncode is None:
                proc.kill()
            await proc.wait()

    elapsed = round(time.monotonic() - started, 2)
    if final is None:
        reason = (f'timed out after {timeout:g}s' if timed_out
                  else 'sandbox process ended unexpectedly (memory/CPU limit?)')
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
