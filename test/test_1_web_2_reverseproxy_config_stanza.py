import logging
import logging
from unittest.mock import call

import pytest

import ibmsecurity.isam.web.reverse_proxy.configuration.entry
import ibmsecurity.isam.web.reverse_proxy.configuration.stanza
import ibmsecurity.isam.web.reverse_proxy.instance
import ibmsecurity.isam.appliance


def getTestData():
    testdata = [
        {
            "inst_name": "default",
            "stanza_id": "custom"
        },
        {
            "inst_name": "default",
            "stanza_id": "jwt:/"
        },
        {
            "inst_name": "test",
            "stanza_id": "custom"
        }
    ]
    return testdata


@pytest.mark.order(after="test_1_web_1_reverseproxy_setup.py::test_create_webseal_instance")
@pytest.mark.parametrize("items", getTestData())
def test_set_stanza(iviaServer, caplog, items) -> None:
    """ibmsecurity/isam/web/reverse_proxy/configuration/stanza.py"""
    caplog.set_level(logging.DEBUG)
    # items is a key-value pair
    logging.log(logging.INFO, items)
    arg = {}
    inst_name, stanza_id = None, None
    for k, v in items.items():
        if k == 'inst_name':
             inst_name = v
             continue
        if k == 'stanza_id':
             stanza_id = v
             continue
        #if k == 'key':
        #    key = v
        #    continue
        arg[k] = v

    returnValue = ibmsecurity.isam.web.reverse_proxy.configuration.stanza.set(iviaServer, inst_name, stanza_id, **arg)
    logging.log(logging.INFO, returnValue)

    if returnValue is not None:
        assert not returnValue.failed()


@pytest.mark.parametrize("items", getTestData())
def test_delete_stanza(iviaServer, caplog, items) -> None:
    """ibmsecurity/isam/web/reverse_proxy/configuration/stanza.py"""
    caplog.set_level(logging.DEBUG)
    # items is a key-value pair
    logging.log(logging.INFO, items)
    arg = {}
    inst_name, stanza_id = None, None
    for k, v in items.items():
        if k == 'inst_name':
             inst_name = v
             continue
        if k == 'stanza_id':
             stanza_id = v
             continue
        #if k == 'key':
        #    key = v
        #    continue
        arg[k] = v

    returnValue = ibmsecurity.isam.web.reverse_proxy.configuration.stanza.delete(iviaServer, inst_name, stanza_id, **arg)
    logging.log(logging.INFO, returnValue)

    if returnValue is not None:
        assert not returnValue.failed()


def test_reverseproxy_commit_before_restart(iviaServer, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    returnValue = ibmsecurity.isam.appliance.commit(iviaServer, publish=True)
    if returnValue is not None:
        assert not returnValue.failed()


@pytest.mark.parametrize("items", getTestData())
def test_reverseproxy_restart_stanza(iviaServer, caplog, items) -> None:
    caplog.set_level(logging.DEBUG)
    arg = {}
    inst_name = None
    for k, v in items.items():
        if k == 'inst_name':
             inst_name = v
             continue
        if k == 'stanza_id':
             stanza_id = v
             continue
        #if k == 'key':
        #    key = v
        #    continue
        arg[k] = v
    returnValue = ibmsecurity.isam.web.reverse_proxy.instance.execute(iviaServer, id=inst_name)
    if returnValue is not None:
        assert not returnValue.failed()


def _setup_compare_mocks(mocker, expected_rp2):
    """Create mocked appliances and stub stanza/entry getters for offline compare() tests."""
    appliance1 = mocker.MagicMock(name="appliance1")
    appliance2 = mocker.MagicMock(name="appliance2")

    stanzas = ["server", "ssl"]
    entries_by_stanza = {
        "server": {"http": ["yes"], "server-name": ["host1"]},
        "ssl": {"https": ["yes"]},
    }

    def fake_stanza_get(appliance, reverseproxy_id):
        if (appliance is appliance1 and reverseproxy_id == "default") or (
            appliance is appliance2 and reverseproxy_id == expected_rp2
        ):
            return {"rc": 0, "data": list(stanzas), "changed": False, "warnings": []}
        return {"rc": 0, "data": [], "changed": False, "warnings": []}

    def fake_entry_get_all(appliance, reverseproxy_id, stanza_id):
        if (appliance is appliance1 and reverseproxy_id == "default") or (
            appliance is appliance2 and reverseproxy_id == expected_rp2
        ):
            return {
                "rc": 0,
                "data": dict(entries_by_stanza.get(stanza_id, {})),
                "changed": False,
                "warnings": [],
            }
        # Mirror entry.get_all() returning {} when reverseproxy_id is missing on the target appliance
        return {"rc": 0, "data": {}, "changed": False, "warnings": []}

    mock_get = mocker.patch.object(
        ibmsecurity.isam.web.reverse_proxy.configuration.stanza,
        "get",
        side_effect=fake_stanza_get,
    )
    mock_get_all = mocker.patch.object(
        ibmsecurity.isam.web.reverse_proxy.configuration.entry,
        "get_all",
        side_effect=fake_entry_get_all,
    )
    return appliance1, appliance2, mock_get, mock_get_all


def test_compare_stanza_different_reverseproxy_ids(mocker) -> None:
    """Verify compare() queries the second appliance using reverseproxy_id2."""
    appliance1, appliance2, mock_get, mock_get_all = _setup_compare_mocks(mocker, "proxy-2")

    result = ibmsecurity.isam.web.reverse_proxy.configuration.stanza.compare(
        appliance1, appliance2, "default", "proxy-2"
    )

    assert result["rc"] == 0
    assert result["data"]["matches"] is True
    assert mock_get.call_args_list == [
        call(appliance1, "default"),
        call(appliance2, "proxy-2"),
    ]
    assert mock_get_all.call_args_list == [
        call(appliance1, "default", "server"),
        call(appliance1, "default", "ssl"),
        call(appliance2, "proxy-2", "server"),
        call(appliance2, "proxy-2", "ssl"),
    ]


@pytest.mark.parametrize("reverseproxy_id2", [None, ""])
def test_compare_stanza_reverseproxy_id2_fallback(mocker, reverseproxy_id2) -> None:
    """Verify compare() falls back to reverseproxy_id when reverseproxy_id2 is None or empty."""
    appliance1, appliance2, mock_get, mock_get_all = _setup_compare_mocks(mocker, "default")

    result = ibmsecurity.isam.web.reverse_proxy.configuration.stanza.compare(
        appliance1, appliance2, "default", reverseproxy_id2
    )

    assert result["rc"] == 0
    assert result["data"]["matches"] is True
    assert mock_get.call_args_list == [
        call(appliance1, "default"),
        call(appliance2, "default"),
    ]
    assert mock_get_all.call_args_list == [
        call(appliance1, "default", "server"),
        call(appliance1, "default", "ssl"),
        call(appliance2, "default", "server"),
        call(appliance2, "default", "ssl"),
    ]
