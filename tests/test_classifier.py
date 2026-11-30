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


def test_registration_rule_requires_two_password_fields():
    tree = {"id": "registration", "type": "form", "label": "Create account",
            "url": "/register", "children": [],
            "evidence": {"forms": [{"fields": [
                {"name": "password", "password": True},
                {"name": "confirm_password", "password": True},
            ]}]}}

    result = classify_tree(tree)

    assert "registration or password change" in result["tags"]
    assert "login" not in result["tags"]


def test_parameter_and_redirect_rules():
    tree = {"id": "redirect", "type": "page", "label": "Continue",
            "url": "https://example.test/open?redirect=/admin&token=abc", "children": [], "evidence": {}}

    result = classify_tree(tree)

    assert "redirect parameter" in result["tags"]
    assert "token parameter" in result["tags"]


def test_observed_api_and_mfa_rules():
    tree = {"id": "mfa", "type": "page", "label": "Security verification",
            "url": "/account/security", "children": [],
            "evidence": {"network_requests": ["https://example.test/graphql"],
                         "forms": [{"fields": [{"name": "totp", "type": "text"}]}]}}

    result = classify_tree(tree)

    assert "API" in result["tags"]
    assert "user account" in result["tags"]
    assert "multi-factor authentication" in result["tags"]


def test_generic_text_does_not_false_positive_search():
    tree = {"id": "page", "type": "page", "label": "Home",
            "url": "https://example.test/home", "children": [], "evidence": {}}

    result = classify_tree(tree)

    assert "search" not in result["tags"]


    def test_classification_preserves_collector_safety_tags():
        tree = {"id": "blocked", "type": "menu_item", "label": "Sign out", "url": "/logout",
            "tags": ["blocked action"], "reason": ["Not followed by safety policy"], "children": [], "evidence": {}}

        result = classify_tree(tree)

        assert "blocked action" in result["tags"]
        assert "logout" in result["tags"]
        assert "Not followed by safety policy" in result["reason"]
