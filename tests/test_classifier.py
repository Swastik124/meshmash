from meshmash.classifier import classify_tree


def test_login_form_rule():
    tree = {"id": "form", "type": "form", "label": "Sign in", "url": "/login", "children": [],
            "evidence": {"forms": [{"fields": [{"name": "password", "password": True}]}]}}

    result = classify_tree(tree)

    assert "login" in result["tags"]
    assert any("password" in reason.lower() for reason in result["reason"])


def test_upload_and_parameter_rules():
    tree = {"id": "page", "type": "page", "label": "Profile upload", "url": "/upload?id=1", "children": [], "evidence": {}}

    result = classify_tree(tree)

    assert "file upload" in result["tags"]
    assert "interesting parameter" in result["tags"]


def test_api_and_admin_rules():
    tree = {"id": "api", "type": "page", "label": "Admin API", "url": "/admin/api/rest/users", "children": [], "evidence": {}}

    result = classify_tree(tree)

    assert "admin area" in result["tags"]
    assert "API" in result["tags"]
