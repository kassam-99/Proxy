"""Import smoke tests for every module in the project."""

import importlib

import pytest

IMPORTABLE_MODULES = [
    "ServerSettings",
    "ServerLogs",
    "ServerFunctions",
    "ServerHandler",
    "ReportGenerator",
    "SysMonitor",
    "file_transfer",
    "proxy_server",
    "proxy_client",
]


@pytest.mark.parametrize("module_name", IMPORTABLE_MODULES)
def test_import_module(module_name):
    assert importlib.import_module(module_name) is not None


def test_key_classes_exist():
    import proxy_client
    import proxy_server
    assert hasattr(proxy_server, "Server_Dashboard")
    assert hasattr(proxy_client, "General_User")
