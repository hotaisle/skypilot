"""Tests for Hot Aisle provider helpers."""

from sky.catalog import hotaisle_catalog
from sky.provision.hotaisle import hotaisle_utils
from sky.provision.hotaisle import instance as hotaisle_instance
from sky.utils import status_lib


def test_hotaisle_catalog_row_from_available_vm():
    vm_type = {
        'Quantity': 2,
        'OnDemandPrice': 1234,
        'Specs': {
            'cpu_cores': 16,
            'ram_capacity': 64 * 1024**3,
            'disk_capacity': 200 * 1024**3,
            'gpus': [{
                'count': 4,
                'manufacturer': 'AMD',
                'model': 'MI300X',
            }],
        },
    }

    row = hotaisle_catalog._row_from_available_vm(vm_type)

    assert row['InstanceType'].startswith('ha-c16-m64-d200-g4xmi300x-')
    assert row['AcceleratorName'] == 'MI300X'
    assert row['AcceleratorCount'] == 4
    assert row['vCPUs'] == 16
    assert row['MemoryGiB'] == 64
    assert row['Price'] == 12.34
    assert row['Region'] == 'global'
    assert '"cpu_cores": 16' in row['Spec']


def test_hotaisle_description_role():
    description = hotaisle_instance._description('cluster1', 'head')

    assert hotaisle_instance._description_role(description, 'cluster1') == (
        'head')
    assert hotaisle_instance._description_role(description, 'cluster2') is None
    assert hotaisle_instance._description_role(None, 'cluster1') is None


def test_hotaisle_status_mapping():
    assert hotaisle_instance._status_to_skypilot('running') == (
        status_lib.ClusterStatus.UP)
    assert hotaisle_instance._status_to_skypilot('shut off') == (
        status_lib.ClusterStatus.STOPPED)
    assert hotaisle_instance._status_to_skypilot('deleted') is None
    assert hotaisle_instance._status_to_skypilot('starting') == (
        status_lib.ClusterStatus.INIT)


def test_hotaisle_credential_file_mounts(monkeypatch, tmp_path):
    token_path = tmp_path / '.hotaisle' / 'token'
    token_path.parent.mkdir()
    token_path.write_text('token')
    monkeypatch.setenv('HOME', str(tmp_path))

    mounts = hotaisle_utils.get_credential_file_mounts()

    assert mounts == {'~/.hotaisle/token': '~/.hotaisle/token'}


def test_hotaisle_request_headers(monkeypatch):
    requests_seen = []

    class FakeResponse:

        ok = True
        status_code = 200

        def json(self):
            return {'ok': True}

    def fake_request(method, url, headers, timeout, **kwargs):
        del timeout
        requests_seen.append((method, url, headers, kwargs))
        return FakeResponse()

    monkeypatch.setattr(hotaisle_utils.requests, 'request', fake_request)
    client = hotaisle_utils.HotAisleClient(api_token='abc',
                                           endpoint='https://example.test/api',
                                           team='team-a')

    assert client.get_virtual_machine('vm 1') == {'ok': True}

    method, url, headers, kwargs = requests_seen[0]
    assert method == 'GET'
    assert url == (
        'https://example.test/api/teams/team-a/virtual_machines/vm%201/')
    assert headers == {'Authorization': 'Token abc'}
    assert kwargs == {}
