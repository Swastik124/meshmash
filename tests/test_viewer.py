import json
from pathlib import Path

from meshmash.viewer import export_html


def test_export_is_offline_and_safe(tmp_path):
    tree = {"id": "root", "type": "site", "label": "<img src=x onerror=alert(1)>", "url": "https://example.test", "tags": [], "reason": [], "children": []}
    output = tmp_path / "map.html"

    export_html(tree, output)
    source = output.read_text(encoding="utf-8")

    assert "d3.v7.9.0.min.js" not in source
    assert "<script src=" not in source
    assert "cdn.jsdelivr.net" not in source
    assert "panel.innerHTML" not in source
    assert "textContent" in source
    assert "meshmash-notes:" in source
    assert "Copyright 2010-2023 Mike Bostock" in source


def test_offline_asset_is_pinned():
    asset = Path("meshmash/assets/d3.v7.9.0.min.js")

    assert asset.exists()
    assert asset.stat().st_size > 100000
    assert asset.with_name("D3-LICENSE.txt").exists()


def test_export_creates_nested_dotted_path(tmp_path):
    tree = {"id": "root", "type": "site", "url": "https://example.test", "children": []}
    output = tmp_path / "results.v2" / "map.html"

    export_html(tree, output)

    assert output.exists()
    assert "const data={" in output.read_text(encoding="utf-8")
