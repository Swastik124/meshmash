from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlparse


WORD_RULES = (
    ("admin", "admin area", "Path or label contains admin"),
    ("administrator", "admin area", "Path or label contains administrator"),
    ("dashboard", "admin area", "Path or label contains dashboard"),
    ("control panel", "admin area", "Label contains control panel"),
    ("manage", "admin area", "Path or label contains manage"),
    ("analytics", "analytics", "Label or path indicates analytics functionality"),
    ("audit", "audit/logging", "Label or path indicates audit or logging functionality"),
    ("invoice", "payment/commerce", "Label or path contains invoice"),
    ("billing", "payment/commerce", "Label or path contains billing"),
    ("cart", "payment/commerce", "Label or path contains cart"),
    ("checkout", "payment/commerce", "Label or path contains checkout"),
    ("payment", "payment/commerce", "Label or path contains payment"),
    ("subscription", "payment/commerce", "Label or path contains subscription"),
    ("pricing", "payment/commerce", "Label or path contains pricing"),
    ("profile", "user account", "Label or path contains profile"),
    ("account", "user account", "Label or path contains account"),
    ("settings", "user account", "Label or path contains settings"),
    ("preferences", "user account", "Label or path contains preferences"),
    ("notification", "notifications", "Label or path indicates notifications"),
    ("search", "search", "Label or path contains search"),
    ("reset", "password reset", "Label or path indicates password reset"),
    ("forgot", "password reset", "Label or path indicates password recovery"),
    ("recover", "password reset", "Label or path indicates account recovery"),
    ("register", "registration", "Label or path indicates registration"),
    ("signup", "registration", "Label or path indicates signup"),
    ("sign up", "registration", "Label indicates signup"),
    ("login", "login", "Label or path indicates login"),
    ("log in", "login", "Label indicates login"),
    ("sign in", "login", "Label indicates sign-in"),
    ("logout", "logout", "Label or path indicates logout"),
    ("log out", "logout", "Label indicates logout"),
    ("oauth", "authentication", "Label or path indicates OAuth authentication"),
    ("openid", "authentication", "Label or path indicates OpenID authentication"),
    ("saml", "authentication", "Label or path indicates SAML authentication"),
    ("mfa", "multi-factor authentication", "Label or path indicates MFA"),
    ("two-factor", "multi-factor authentication", "Label or path indicates two-factor authentication"),
    ("export", "export", "Label or path indicates data export"),
    ("import", "import", "Label or path indicates data import"),
    ("download", "download", "Label or path indicates a download"),
    ("upload", "file upload", "Label or path indicates upload"),
    ("attachment", "file upload", "Label or path indicates file attachment"),
    ("webhook", "integration", "Label or path indicates a webhook"),
    ("graphql", "API", "Label or path indicates GraphQL"),
    ("websocket", "API", "Label or path indicates WebSocket traffic"),
    ("swagger", "API documentation", "Label or path indicates API documentation"),
    ("openapi", "API documentation", "Label or path indicates OpenAPI documentation"),
    ("documentation", "documentation", "Label or path indicates documentation"),
    ("help", "help/support", "Label or path indicates help"),
    ("support", "help/support", "Label or path indicates support"),
    ("contact", "contact", "Label or path indicates contact functionality"),
    ("delete", "destructive action", "Label indicates a destructive action"),
    ("remove", "destructive action", "Label indicates removal functionality"),
    ("purge", "destructive action", "Label indicates purge functionality"),
)

PARAMETER_RULES = {
    "id": ("identifier parameter", "URL parameter may reference an object identifier"),
    "user": ("identifier parameter", "URL parameter references a user"),
    "username": ("identifier parameter", "URL parameter references a username"),
    "file": ("file parameter", "URL parameter may reference a file"),
    "filename": ("file parameter", "URL parameter may reference a filename"),
    "path": ("path parameter", "URL parameter may carry a filesystem or resource path"),
    "url": ("URL parameter", "URL parameter carries a remote or internal URL"),
    "uri": ("URL parameter", "URI parameter carries a resource identifier"),
    "redirect": ("redirect parameter", "URL parameter controls navigation or redirection"),
    "next": ("redirect parameter", "Parameter may control post-action navigation"),
    "return": ("redirect parameter", "Parameter may control return navigation"),
    "callback": ("callback parameter", "Parameter may control callback navigation"),
    "token": ("token parameter", "URL parameter carries a token"),
    "key": ("sensitive parameter", "URL parameter carries a key"),
    "page": ("pagination parameter", "URL parameter controls pagination"),
    "limit": ("pagination parameter", "URL parameter controls result limits"),
    "sort": ("sorting parameter", "URL parameter controls result sorting"),
    "filter": ("filter parameter", "URL parameter controls result filtering"),
    "q": ("search parameter", "URL parameter carries a search query"),
    "query": ("search parameter", "URL parameter carries a search query"),
    "search": ("search parameter", "URL parameter carries a search query"),
}


def _has_word(text: str, word: str) -> bool:
    return re.search(r"(^|[^a-z0-9])" + re.escape(word) + r"($|[^a-z0-9])", text) is not None


def classify(node: dict) -> dict:
    tags: list[str] = list(node.get("tags", []))
    reasons: list[str] = list(node.get("reason", []))

    def add(tag: str, reason: str) -> None:
        if tag not in tags:
            tags.append(tag)
            reasons.append(reason)

    label = str(node.get("label", "")).lower()
    url = str(node.get("url", "") or node.get("label", ""))
    parsed = urlparse(url)
    path = unquote(parsed.path).lower()
    label_and_path = f"{label} {path}"

    evidence = node.get("evidence", {}) if isinstance(node.get("evidence", {}), dict) else {}
    forms = evidence.get("forms", []) if isinstance(evidence.get("forms", []), list) else []

    password_forms = [form for form in forms if any(field.get("password") for field in form.get("fields", []))]
    total_password_fields = sum(sum(1 for field in form.get("fields", []) if field.get("password")) for form in password_forms)
    if total_password_fields >= 2:
        add("registration or password change", "Evidence contains two or more password fields")
    elif password_forms:
        add("login", "Evidence contains a password field")

    all_fields = [field for form in forms for field in form.get("fields", [])]
    field_names = {str(field.get("name", "")).lower() for field in all_fields}
    if any(field.get("file") for field in all_fields):
        add("file upload", "Form evidence contains a file input")
    if field_names & {"email", "e_mail", "mail"}:
        add("email capture", "Form contains an email field")
    if field_names & {"otp", "totp", "mfa_code", "two_factor"}:
        add("multi-factor authentication", "Form contains a multi-factor authentication field")

    for keyword, tag, reason in WORD_RULES:
        if _has_word(label_and_path, keyword):
            add(tag, reason)

    if re.search(r"/(api|rest|v[0-9]+)(/|$)", path):
        add("API", "URL path contains an API or versioned REST segment")
    if "/graphql" in path:
        add("API", "URL path contains a GraphQL endpoint")

    network_requests = evidence.get("network_requests", [])
    network_text = " ".join(str(request) for request in network_requests).lower()
    if re.search(r"(?:/graphql|graphql\?)", network_text):
        add("API", "Observed network traffic requests a GraphQL endpoint")
    if re.search(r"(?:/api/|/rest/|/v[0-9]+/)", network_text):
        add("API", "Observed network traffic requests an API endpoint")

    scripts = evidence.get("scripts", [])
    script_text = " ".join(str(script) for script in scripts).lower()
    if re.search(r"fetch\s*\(|xmlhttprequest|axios", script_text):
        add("API client", "Page evidence contains browser API request code")

    for parameter, (tag, reason) in PARAMETER_RULES.items():
        if parameter in parse_qs(parsed.query, keep_blank_values=True):
            add(tag, reason)
            if parameter in {"id", "user", "file", "url", "uri", "redirect", "next", "return", "callback", "path"}:
                add("interesting parameter", f"URL parameter '{parameter}' may warrant manual testing")

    node["tags"] = tags
    node["reason"] = reasons
    for child in node.get("children", []):
        classify(child)
    return node


def classify_tree(tree: dict) -> dict:
    return classify(tree)
