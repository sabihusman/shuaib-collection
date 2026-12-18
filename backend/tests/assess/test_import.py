import importlib


def test_assess_package_imports():
    assert importlib.import_module("assess") is not None
