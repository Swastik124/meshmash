from pathlib import Path


def test_burp_wrapper_contains_load_entrypoint():
    source = Path("burp/meshmash_burp.py").read_text(encoding="utf-8")

    assert "def load(montoya_api):" in source
    assert "registerSuiteTab" in source
    assert "meshmash" in source
