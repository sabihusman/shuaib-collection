import importlib


def test_pipeline_package_imports():
    assert importlib.import_module("pipeline") is not None
