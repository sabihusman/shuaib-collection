import importlib


def test_shop_package_imports():
    assert importlib.import_module("shop") is not None
