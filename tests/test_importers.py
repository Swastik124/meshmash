from meshmash.collector import import_har, import_katana, merge_imported_nodes


def test_import_har(tmp_path):
    har = tmp_path / "traffic.har"
    har.write_text('{"log":{"entries":[{"request":{"method":"GET","url":"https://example.test/api/users?id=1","headers":[]}}]}}', encoding="utf-8")

    nodes = import_har(har)

    assert len(nodes) == 1
    assert nodes[0]["url"] == "https://example.test/api/users?id=1"
    assert nodes[0]["evidence"]["source"] == "HAR"


def test_import_katana_json_lines(tmp_path):
    katana = tmp_path / "katana.txt"
    katana.write_text('{"url":"https://example.test/admin"}\nhttps://example.test/login\n', encoding="utf-8")

    nodes = import_katana(katana)

    assert {node["url"] for node in nodes} == {"https://example.test/admin", "https://example.test/login"}


def test_merge_existing_and_imported_nodes():
    tree = {"id": "site", "url": "https://example.test", "children": [{"id": "existing", "url": "https://example.test/api", "evidence": {}, "children": []}]}
    imported = [{"id": "imported", "url": "https://example.test/api", "evidence": {"source": "HAR", "network_requests": ["https://example.test/api"]}, "children": []}]

    result = merge_imported_nodes(tree, imported)

    existing = result["children"][0]
    assert existing["evidence"]["sources"] == ["HAR"]


def test_import_id_is_stable(tmp_path):
    har = tmp_path / "traffic.har"
    har.write_text('{"log":{"entries":[{"request":{"method":"GET","url":"https://example.test/api","headers":[]}}]}}', encoding="utf-8")

    first = import_har(har)[0]["id"]
    second = import_har(har)[0]["id"]

    assert first == second


def test_import_filters_out_of_scope(tmp_path):
    har = tmp_path / "traffic.har"
    har.write_text('{"log":{"entries":[{"request":{"url":"https://outside.test/api"}},{"request":{"url":"https://example.test/api"}}]}}', encoding="utf-8")

    nodes = import_har(har, {"example.test"})

    assert [node["url"] for node in nodes] == ["https://example.test/api"]


def test_imported_pages_are_grouped_by_path():
    tree = {"id": "site-root", "type": "site", "url": "https://example.test", "children": []}
    imported = [{"id": "api-users", "type": "page", "url": "https://example.test/api/v1/users", "children": [], "evidence": {}}]

    result = merge_imported_nodes(tree, imported)

    assert result["children"][0]["label"] == "api"
    assert result["children"][0]["children"][0]["label"] == "v1"
