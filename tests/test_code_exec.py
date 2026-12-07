import pytest

from mcp_openstack_ops.code_exec.runner import run_sandboxed
from mcp_openstack_ops.code_exec.sandbox_child import SandboxViolation, validate_code

CALLS = []


def fake_list_things(kind='a'):
    CALLS.append(kind)
    return [{'id': i, 'status': 'ACTIVE' if i % 2 else 'ERROR', 'meta': {'x': i}} for i in range(10)]


def fake_get_boom():
    raise ValueError('upstream exploded')


API = {'list_things': fake_list_things, 'get_boom': fake_get_boom}


def run(code, **kw):
    return run_sandboxed(code, API, timeout=kw.pop('timeout', 15), **kw)


# ---- happy path ----------------------------------------------------------

def test_prints_filtered_data_and_helpers():
    r = run('rows = list_things()\nprint(count_by(rows, "status"))\nshow(pick(rows[:2], "id", "meta.x"))')
    assert r['success'], r
    assert "'ACTIVE': 5" in r['output'] and "'ERROR': 5" in r['output']
    assert '[{"id":0,"meta.x":0},{"id":1,"meta.x":1}]' in r['output']
    assert r['calls'] == 1


def test_result_variable_is_returned():
    r = run('result = {"n": len(list_things())}')
    assert r['success'] and r['result'] == {'n': 10}


def test_preloaded_stdlib_helpers_work():
    r = run('print(Counter("aab").most_common(1), statistics.mean([1, 2, 3]), math.floor(2.7), '
            'json.dumps({"a": 1}), re.findall(r"\\d+", "a1b22"))')
    assert r['success'], r
    assert "[('a', 2)] 2 2 {\"a\": 1} ['1', '22']" in r['output']


def test_api_error_is_catchable_in_code():
    r = run('try:\n    get_boom()\nexcept Exception as e:\n    print("caught", e)')
    assert r['success'], r
    assert 'caught' in r['output'] and 'upstream exploded' in r['output']


def test_runtime_error_reports_line():
    r = run('x = 1\ny = x / 0')
    assert not r['success'] and 'line 2' in r['error'] and 'ZeroDivisionError' in r['error']


# ---- read-only allowlist ---------------------------------------------------

def test_functions_outside_allowlist_do_not_exist():
    r = run('set_volume("x", "delete")')
    assert not r['success'] and 'NameError' in r['error']


# ---- validator rejections --------------------------------------------------

@pytest.mark.parametrize('code', [
    'import os',
    'from os import path',
    '().__class__',
    'x = __import__("os")',
    'open("/etc/passwd")',
    'eval("1")',
    'exec("1")',
    'getattr(list, "x")',
    '"{0.__class__}".format(1)',
    '"{}".format_map({})',
    'class A: pass',
    'with x: pass',
    'def f():\n    return f.__globals__',
    'g = (i for i in [1])\ng.gi_frame',
    'type(1)',
    'vars()',
    'match 1:\n    case object(__class__=c):\n        print(c)',
])
def test_validator_rejects(code):
    with pytest.raises(SandboxViolation):
        validate_code(code)


def test_validator_rejects_oversized_code():
    with pytest.raises(SandboxViolation):
        validate_code('x = 1\n' * 10000)


def test_rejected_code_never_runs():
    CALLS.clear()
    r = run('list_things()\nimport os')
    assert not r['success'] and 'imports are not allowed' in r['error']
    assert CALLS == []


# ---- isolation -------------------------------------------------------------

def test_curated_modules_do_not_leak_real_modules():
    # real json exposes json.codecs (-> file access); the curated one must not
    r = run('json.codecs')
    assert not r['success'] and 'AttributeError' in r['error']


def test_child_has_no_credentials_in_environment(monkeypatch):
    monkeypatch.setenv('OS_PASSWORD', 'super-secret')
    # no way to read env from agent code at all; and the validator blocks the usual routes
    for code in ('os.environ', 'print(environ)', 'sys.modules'):
        r = run(code)
        assert not r['success'] and 'NameError' in r['error']


# ---- limits ----------------------------------------------------------------

def test_infinite_loop_is_killed_by_timeout():
    r = run('while True:\n    pass', timeout=2)
    assert not r['success'] and ('timed out' in r['error'] or 'ended unexpectedly' in r['error'])


def test_output_is_truncated():
    r = run('for i in range(100000):\n    print("x" * 50)', max_output=500)
    assert r['success'] and r['truncated'] and len(r['output']) <= 600


def test_large_result_is_truncated():
    r = run('result = ["y" * 100] * 1000', max_output=500)
    assert r['truncated'] and len(r['result']) <= 500


def test_call_budget_enforced():
    r = run('n = 0\nfor i in range(10):\n    try:\n        list_things()\n        n += 1\n    except Exception:\n        break\nprint(n)',
            max_calls=3)
    assert r['success'] and r['output'].strip() == '3'


def test_memory_bomb_does_not_take_down_parent():
    r = run('x = "a" * (10 ** 10)', memory_mb=128)
    assert not r['success']
