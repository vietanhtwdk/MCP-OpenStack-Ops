import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from mcp_openstack_ops.code_exec import catalog
from mcp_openstack_ops.mcp_main import mcp
from mcp_openstack_ops.tools.openstack_execute import openstack_execute
from mcp_openstack_ops.tools.openstack_search_functions import (
    openstack_search_functions,
)

ROOT = Path(__file__).resolve().parents[1]


def fake_tool(name, properties, required=(), description='Summary line.\n\nArgs:\n    x: thing', read_only=True, run=None):
    async def default_run(arguments):
        return SimpleNamespace(content=[SimpleNamespace(text=json.dumps({'tool': name, 'arguments': arguments}))])

    return SimpleNamespace(
        name=name, description=description,
        annotations=SimpleNamespace(readOnlyHint=read_only) if read_only is not None else None,
        parameters={'properties': {k: {'default': v} for k, v in properties.items()}, 'required': list(required)},
        run=run or default_run,
    )


@pytest.fixture
def tools():
    captured = catalog.capture_read_tools([
        fake_tool('get_things', {'name': '', 'limit': 50}),
        fake_tool('get_one', {'thing_id': None}, required=['thing_id'], description='One thing.'),
        fake_tool('set_things', {'name': ''}, read_only=False),
        fake_tool('plain', {}, read_only=None),
    ])
    yield captured
    catalog.capture_read_tools([])


def test_only_read_only_tools_are_captured(tools):
    assert tools == ['get_one', 'get_things']
    assert 'set_things' not in catalog.readonly_api()


@pytest.mark.asyncio
async def test_positional_and_keyword_arguments_map_to_the_tool(tools):
    api = catalog.readonly_api()
    assert (await api['get_things']('a', limit=5))['arguments'] == {'name': 'a', 'limit': 5}
    with pytest.raises(TypeError):
        await api['get_things']('a', 1, 2)
    with pytest.raises(TypeError):
        await api['get_things']('a', name='b')


def test_search_by_empty_keyword_and_exact_name(tools):
    assert catalog.search_functions('')['functions'] == ['get_one', 'get_things']
    found = catalog.search_functions('things')
    assert [m['name'] for m in found['matches']] == ['get_things']
    assert found['matches'][0]['signature'] == "(name='', limit=50)"
    exact = catalog.search_functions('get_one')
    assert exact['signature'] == '(thing_id)' and exact['doc'] == 'One thing.'
    assert 'hint' in catalog.search_functions('zzz')


@pytest.mark.asyncio
async def test_execute_runs_code_against_registered_tools(tools):
    out = json.loads(await openstack_execute('r = get_things("n", limit=3)\nprint(r["arguments"]["limit"])'))
    assert out['success'] and out['output'].strip() == '3' and out['calls'] == 1


@pytest.mark.asyncio
async def test_tool_failure_is_catchable_in_code():
    async def boom(arguments):
        raise ValueError('upstream exploded')

    catalog.capture_read_tools([fake_tool('get_boom', {}, run=boom)])
    try:
        out = json.loads(await openstack_execute(
            'try:\n    get_boom()\nexcept Exception as e:\n    print("caught", e)'))
    finally:
        catalog.capture_read_tools([])
    assert out['success'] and 'upstream exploded' in out['output']


@pytest.mark.asyncio
async def test_real_registered_read_tools_are_reachable_and_writes_are_not(monkeypatch):
    # Magnum's template diff is a real registered tool; stub only its cloud call.
    monkeypatch.setattr('mcp_openstack_ops.tools.get_magnum_template_diff._diff_magnum_cluster_templates',
                        lambda a, b: {'success': True, 'identical': a == b})
    catalog.capture_read_tools(await mcp.list_tools())
    try:
        api = catalog.readonly_api()
        assert 'get_magnum_template_diff' in api and 'get_instance' in api
        assert not any(name.startswith('set_') for name in api)
        out = json.loads(await openstack_execute('print(get_magnum_template_diff("a", "a")["identical"])'))
        assert out['success'] and out['output'].strip() == 'True'
        found = json.loads(await openstack_search_functions('magnum'))
        assert 'get_magnum_clusters' in {m['name'] for m in found['matches']}
    finally:
        catalog.capture_read_tools([])


def _listed(mode):
    script = ('import asyncio\nfrom mcp_openstack_ops.mcp_main import mcp\n'
              'print(sorted(t.name for t in asyncio.run(mcp.list_tools())))')
    env = {**os.environ, 'MCP_TOOL_MODE': mode, 'ALLOW_MODIFY_OPERATIONS': 'true'}
    result = subprocess.run([sys.executable, '-c', script], check=False, cwd=ROOT, capture_output=True,
                            text=True, timeout=90, env=env)
    assert result.returncode == 0, result.stderr
    return eval(result.stdout.strip().splitlines()[-1])


def test_code_mode_exposes_only_the_two_code_tools():
    assert _listed('code') == ['openstack_execute', 'openstack_search_functions']


def test_default_mode_has_no_code_tools():
    names = _listed('full')
    assert 'openstack_execute' not in names and 'get_magnum_clusters' in names and 'set_instance' in names


def test_invalid_mode_is_rejected():
    result = subprocess.run([sys.executable, '-c', 'import mcp_openstack_ops.mcp_main'], check=False, cwd=ROOT,
                            capture_output=True, text=True, timeout=90, env={**os.environ, 'MCP_TOOL_MODE': 'bogus'})
    assert result.returncode != 0 and 'MCP_TOOL_MODE' in result.stderr


