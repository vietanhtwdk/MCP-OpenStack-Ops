import os
import subprocess
import sys
from pathlib import Path

import pytest

from mcp_openstack_ops.paging import Page
from mcp_openstack_ops.services import capi

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def fresh_cache():
    capi.reset_capi_client_cache()
    yield
    capi.reset_capi_client_cache()


def test_conditions_from_v1beta1_and_deprecated_location():
    v1beta1 = {'status': {'conditions': [{'type': 'Ready', 'status': 'False', 'reason': 'X'}]}}
    v1beta2 = {'status': {'deprecated': {'v1beta1': {'conditions': [{'type': 'Ready', 'status': 'True'}]}}}}
    assert capi._conditions(v1beta1)[0]['reason'] == 'X'
    assert capi._conditions(v1beta2)[0]['status'] == 'True'
    assert [c['type'] for c in capi._failing(capi._conditions(v1beta1))] == ['Ready']
    assert capi._failing(capi._conditions(v1beta2)) == []


def test_failure_extraction():
    assert capi._failure({'status': {}}) is None
    assert capi._failure({'status': {'failureReason': 'CreateError', 'failureMessage': 'boom'}}) == {
        'reason': 'CreateError', 'message': 'boom'}


def test_not_configured_without_kubeconfig(monkeypatch):
    monkeypatch.delenv('CAPI_KUBECONFIG', raising=False)
    result = capi.list_capi_clusters()
    assert result['success'] is False and result['error_type'] == 'not_configured'


def test_kubeconfig_path_must_exist(monkeypatch):
    monkeypatch.setenv('CAPI_KUBECONFIG', '/nonexistent/kubeconfig')
    assert capi.list_capi_clusters()['error_type'] == 'not_configured'


def test_error_classification():
    class ApiExc(Exception):
        def __init__(self, status):
            self.status = status

    assert capi._error(ApiExc(404), 'x')['error_type'] == 'not_found'
    assert capi._error(ApiExc(403), 'x')['error_type'] == 'forbidden_or_scope'
    assert capi._error(LookupError('crd missing'), 'x')['error_type'] == 'not_found'


def test_cluster_list_is_paged(monkeypatch):
    objects = [{'metadata': {'name': f'kube-{i}'}, 'status': {}} for i in range(3)]
    monkeypatch.setattr(capi, '_get_clients', lambda: object())
    monkeypatch.setattr(capi, '_list', lambda *args, **kwargs: objects)
    first = capi.list_capi_clusters(page=Page(limit=2))
    assert len(first['clusters']) == 2 and first['has_next'] and first['next_marker'] == '2'
    last = capi.list_capi_clusters(page=Page(limit=2, marker='2'))
    assert len(last['clusters']) == 1 and not last['has_next']


def _registered(env):
    script = ('import asyncio\nfrom mcp_openstack_ops.mcp_main import mcp\n'
              'print(sorted(t.name for t in asyncio.run(mcp.list_tools()) if "capi" in t.name))')
    result = subprocess.run([sys.executable, '-c', script], check=False, cwd=ROOT, capture_output=True,
                            text=True, timeout=60, env={**os.environ, **env})
    assert result.returncode == 0, result.stderr
    return result.stdout.strip().splitlines()[-1]


def test_management_cluster_tools_exist_only_with_a_kubeconfig():
    off = _registered({'CAPI_KUBECONFIG': ''})
    on = _registered({'CAPI_KUBECONFIG': '/some/kubeconfig'})
    assert off == "['get_magnum_capi_mapping']"
    assert on == "['get_capi_clusters', 'get_capi_controller_health', 'get_magnum_capi_mapping']"
