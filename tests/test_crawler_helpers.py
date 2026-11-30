from meshmash.collector.crawler import _add_page_by_path, _is_blocked, _node_id, _normalize_url


def test_normalize_url_collapses_pagination_variants():
    first = _normalize_url("https://example.test/items?page=1")
    later = _normalize_url("https://example.test/items?page=500")

    assert first == later


def test_ids_include_parent_identity():
    first = _node_id("menu-item", "/profile", "page-one", 1)
    second = _node_id("menu-item", "/profile", "page-two", 1)

    assert first != second


def test_pages_are_grouped_by_path_without_duplicate_link_nodes():
    site = {"id": "site-root", "children": []}
    first = {"id": "page-a", "type": "page", "url": "https://example.test/admin/users", "children": []}
    second = {"id": "page-b", "type": "page", "url": "https://example.test/admin/audit", "children": []}

    _add_page_by_path(site, first)
    _add_page_by_path(site, second)

    assert len(site["children"]) == 1
    assert site["children"][0]["label"] == "admin"
    leaf_areas = site["children"][0]["children"]
    assert {node["label"] for node in leaf_areas} == {"users", "audit"}
    assert {node["url"] for area in leaf_areas for node in area["children"] if node["type"] == "page"} == {
        "https://example.test/admin/users",
        "https://example.test/admin/audit",
    }


def test_blocked_actions_are_detected_from_label_or_url():
    block_list = ["logout", "sign out", "delete", "remove"]

    assert _is_blocked("Sign out", "/account", block_list)
    assert _is_blocked("Remove item", "/delete?id=1", block_list)
    assert not _is_blocked("Profile", "/account/profile", block_list)
