import pytest

from mcp_openstack_ops.services import capi, common, magnum


def test_dual_timestamp_none_stays_none():
    assert common.dual_timestamp(None) is None
    assert common.dual_timestamp('') is None
    assert common.dual_timestamp('not-a-date') is None


def test_dual_timestamp_converts_naive_utc_to_ict():
    ts = common.dual_timestamp('2026-10-09T08:00:00.000000')
    assert ts['utc'].startswith('2026-10-09T08:00:00')
    assert ts['ict'].startswith('2026-10-09T15:00:00')


def test_classify_reads_status_from_raw_requests_error():
    class Resp:
        status_code = 404

    class RawError(Exception):
        response = Resp()

    assert common.classify_openstack_error(RawError()) == 'not_found'


def test_capi_conditions_from_v1beta1_and_deprecated_location():
    v1beta1 = {'status': {'conditions': [{'type': 'Ready', 'status': 'False', 'reason': 'X'}]}}
    v1beta2 = {'status': {'deprecated': {'v1beta1': {'conditions': [{'type': 'Ready', 'status': 'True'}]}}}}
    assert capi._conditions(v1beta1)[0]['reason'] == 'X'
    assert capi._conditions(v1beta2)[0]['status'] == 'True'
    assert [c['type'] for c in capi._failing(capi._conditions(v1beta1))] == ['Ready']
    assert capi._failing(capi._conditions(v1beta2)) == []


def test_capi_failure_extraction():
    assert capi._failure({'status': {}}) is None
    assert capi._failure({'status': {'failureReason': 'CreateError', 'failureMessage': 'boom'}}) == {
        'reason': 'CreateError', 'message': 'boom'}


def test_capi_not_configured_without_kubeconfig(monkeypatch):
    monkeypatch.delenv('CAPI_KUBECONFIG', raising=False)
    capi.reset_capi_client_cache()
    result = capi.list_capi_clusters()
    assert result['success'] is False
    assert result['error_type'] == 'not_configured'


def test_capi_kubeconfig_path_must_exist(monkeypatch):
    monkeypatch.setenv('CAPI_KUBECONFIG', '/nonexistent/kubeconfig')
    capi.reset_capi_client_cache()
    assert capi.list_capi_clusters()['error_type'] == 'not_configured'


def test_capi_error_classification():
    class ApiExc(Exception):
        def __init__(self, status):
            self.status = status

    assert capi._error(ApiExc(404), 'x')['error_type'] == 'not_found'
    assert capi._error(ApiExc(403), 'x')['error_type'] == 'forbidden_or_scope'
    assert capi._error(LookupError('crd missing'), 'x')['error_type'] == 'not_found'


def test_magnum_template_diff(monkeypatch):
    templates = {
        'a': {'uuid': 'a', 'name': 'tpl-a', 'image_id': 'img1', 'labels': {'kube_tag': 'v1', 'same': '1', 'only_a': 'x'}},
        'b': {'uuid': 'b', 'name': 'tpl-b', 'image_id': 'img2', 'labels': {'kube_tag': 'v2', 'same': '1', 'only_b': 'y'}},
    }

    def fake_get(conn, path, params=None):
        return templates[path.rsplit('/', 1)[1]]

    monkeypatch.setattr(magnum, '_magnum_get', fake_get)
    monkeypatch.setattr('mcp_openstack_ops.connection.get_openstack_connection', lambda: object())

    diff = magnum.diff_magnum_cluster_templates('a', 'b')
    assert diff['identical'] is False
    assert diff['field_differences']['image_id'] == {'a': 'img1', 'b': 'img2'}
    assert diff['label_differences']['only_in_a'] == {'only_a': 'x'}
    assert diff['label_differences']['only_in_b'] == {'only_b': 'y'}
    assert diff['label_differences']['different'] == {'kube_tag': {'a': 'v1', 'b': 'v2'}}

    same = magnum.diff_magnum_cluster_templates('a', 'a')
    assert same['identical'] is True
