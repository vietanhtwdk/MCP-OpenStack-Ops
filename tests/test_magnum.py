import json

import pytest
from fastmcp.exceptions import ToolError

from mcp_openstack_ops.paging import Page
from mcp_openstack_ops.services import common, magnum
from mcp_openstack_ops.tools.get_magnum_clusters import get_magnum_clusters

CLUSTERS = {
    f'c{i}': {'uuid': f'c{i}', 'name': f'cluster-{i}', 'status': 'CREATE_COMPLETE',
              'health_status': 'HEALTHY', 'project_id': 'p-mine' if i % 2 == 0 else 'p-other',
              'created_at': '2026-10-09T08:00:00+00:00'}
    for i in range(5)
}


class FakeConn:
    current_project_id = 'p-mine'


@pytest.fixture
def fake_magnum(monkeypatch):
    fetched = []

    def fake_get(conn, path, params=None):
        fetched.append(path)
        if path == '/clusters':
            return {'clusters': [{'uuid': u, 'name': c['name']} for u, c in CLUSTERS.items()]}
        return CLUSTERS[path.rsplit('/', 1)[1]]

    monkeypatch.setattr(magnum, '_magnum_get', fake_get)
    monkeypatch.setattr(magnum, 'get_openstack_connection', FakeConn)
    monkeypatch.setattr(magnum, 'get_project_names', lambda conn: {'p-mine': 'mine', 'p-other': 'other'})
    monkeypatch.setattr(magnum, 'cross_project_items_scope', lambda items: {'all_projects': True})
    return fetched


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


def test_clusters_default_keeps_only_current_project(fake_magnum):
    result = magnum.list_magnum_clusters()
    assert [c['id'] for c in result['clusters']] == ['c0', 'c2', 'c4']
    assert result['clusters'][0]['project_name'] == 'mine'
    assert 'scope' not in result


def test_clusters_all_projects_adds_scope(fake_magnum):
    result = magnum.list_magnum_clusters(all_projects=True)
    assert len(result['clusters']) == 5
    assert result['scope'] == {'all_projects': True}


def test_clusters_page_fetches_detail_only_for_the_page(fake_magnum):
    page = Page(limit=2)
    result = magnum.list_magnum_clusters(all_projects=True, page=page)
    assert [c['id'] for c in result['clusters']] == ['c0', 'c1']
    assert result['has_next'] is True and result['next_marker'] == '2'
    assert fake_magnum == ['/clusters', '/clusters/c0', '/clusters/c1']

    nxt = magnum.list_magnum_clusters(all_projects=True, page=Page(limit=2, marker=result['next_marker']))
    assert [c['id'] for c in nxt['clusters']] == ['c2', 'c3']


def test_clusters_page_filters_after_slicing(fake_magnum):
    result = magnum.list_magnum_clusters(page=Page(limit=2))
    assert [c['id'] for c in result['clusters']] == ['c0']
    assert result['count'] == 1 and result['has_next'] is True


def test_templates_and_nodegroups_are_paged(monkeypatch):
    monkeypatch.setattr(magnum, 'get_openstack_connection', FakeConn)

    def fake_get(conn, path, params=None):
        if path == '/clustertemplates':
            return {'clustertemplates': [{'uuid': f't{i}'} for i in range(3)]}
        return {'nodegroups': [{'uuid': f'g{i}'} for i in range(3)]}

    monkeypatch.setattr(magnum, '_magnum_get', fake_get)
    templates = magnum.list_magnum_cluster_templates(page=Page(limit=2))
    assert [t['id'] for t in templates['cluster_templates']] == ['t0', 't1'] and templates['has_next']
    groups = magnum.list_magnum_nodegroups('c0', page=Page(limit=2, marker='2'))
    assert [g['id'] for g in groups['nodegroups']] == ['g2'] and not groups['has_next']


def test_missing_cluster_reports_not_found(monkeypatch):
    class NotFound(Exception):
        class response:
            status_code = 404

    def fake_get(conn, path, params=None):
        raise NotFound('gone')

    monkeypatch.setattr(magnum, 'get_openstack_connection', FakeConn)
    monkeypatch.setattr(magnum, '_magnum_get', fake_get)
    result = magnum.get_magnum_cluster('nope')
    assert result['success'] is False and result['error_type'] == 'not_found'


def test_template_diff(monkeypatch):
    templates = {
        'a': {'uuid': 'a', 'name': 'tpl-a', 'image_id': 'img1', 'labels': {'kube_tag': 'v1', 'same': '1', 'only_a': 'x'}},
        'b': {'uuid': 'b', 'name': 'tpl-b', 'image_id': 'img2', 'labels': {'kube_tag': 'v2', 'same': '1', 'only_b': 'y'}},
    }
    monkeypatch.setattr(magnum, 'get_openstack_connection', FakeConn)
    monkeypatch.setattr(magnum, '_magnum_get', lambda conn, path, params=None: templates[path.rsplit('/', 1)[1]])

    diff = magnum.diff_magnum_cluster_templates('a', 'b')
    assert diff['identical'] is False
    assert diff['field_differences']['image_id'] == {'a': 'img1', 'b': 'img2'}
    assert diff['label_differences']['only_in_a'] == {'only_a': 'x'}
    assert diff['label_differences']['only_in_b'] == {'only_b': 'y'}
    assert diff['label_differences']['different'] == {'kube_tag': {'a': 'v1', 'b': 'v2'}}
    assert magnum.diff_magnum_cluster_templates('a', 'a')['identical'] is True


@pytest.mark.asyncio
async def test_tool_returns_paged_json(monkeypatch):
    monkeypatch.setattr('mcp_openstack_ops.tools.get_magnum_clusters._list_magnum_clusters',
                        lambda all_projects, page: {'success': True, 'clusters': [], **page.fields(0)})
    data = json.loads(await get_magnum_clusters(limit=5))
    assert data['limit'] == 5 and data['has_next'] is False


@pytest.mark.asyncio
async def test_all_projects_needs_the_server_switch(monkeypatch):
    monkeypatch.delenv('ALLOW_CROSS_PROJECT_READ', raising=False)
    with pytest.raises(ToolError):
        await get_magnum_clusters(all_projects=True)


@pytest.mark.asyncio
async def test_all_projects_rejects_a_single_cluster():
    with pytest.raises(ToolError):
        await get_magnum_clusters(cluster='c0', all_projects=True)
