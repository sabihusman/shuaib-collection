import importlib


def test_api_package_imports():
    assert importlib.import_module("api") is not None
