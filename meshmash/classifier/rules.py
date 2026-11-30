from __future__ import annotations

from urllib.parse import parse_qs, urlparse


def classify(node: dict) -> dict:
    tags: list[str] = []
    reasons: list[str] = []

    text = " ".join([
        str(node.get("label", "")), str(node.get("url", "")),
        " ".join(str(v) for v in node.get("evidence", {}).values()),
    ]).lower()

    def add(tag: str, reason: str) -> None:
        if tag not in tags:
            tags.append(tag)
            reasons.append(reason)

    evidence = node.get("evidence", {})
    forms = evidence.get("forms", []) if isinstance(evidence, dict) else []
    password_forms = [form for form in forms if any(field.get("password") for field in form.get("fields", []))]
    if len(password_forms) > 1:
        add("login", "Contains at least two password fields, suggesting registration or password change")
    elif password_forms:
        add("login", "Form contains a password field")

    file_fields = [field for form in forms for field in form.get("fields", []) if field.get("file")]
    if file_fields or "upload" in text:
        add("file upload", "Accepts a file input or its path/label contains upload")

    for keyword, tag, reason in (
        ("admin", "admin area", "Path or label contains admin"),
        ("dashboard", "admin area", "Path or label contains dashboard"),
        ("manage", "admin area", "Path or label contains manage"),
    ):
        if keyword in text:
            add(tag, reason)

    if any(part in text for part in ("/api/", "/graphql", "/rest/")):
        add("API", "Path contains an API endpoint pattern")
    if any(word in text for word in ("cart", "checkout", "payment", "invoice")):
        add("payment/commerce", "Label or path contains commerce terminology")
    if any(word in text for word in ("profile", "account", "settings")):
        add("user account", "Label or path contains account terminology")
    if any(word in text for word in ("search", "query", "q=")):
        add("search", "Label or path contains search terminology")
    if any(word in text for word in ("reset", "forgot")):
        add("password reset", "Label or path contains password reset terminology")

    for parameter in parse_qs(urlparse(str(node.get("url", ""))).query):
        if parameter.lower() in {"id", "user", "file", "url", "redirect"}:
            add("interesting parameter", f"URL parameter '{parameter}' may warrant manual testing")

    node["tags"] = tags
    node["reason"] = reasons
    for child in node.get("children", []):
        classify(child)
    return node


def classify_tree(tree: dict) -> dict:
    return classify(tree)
