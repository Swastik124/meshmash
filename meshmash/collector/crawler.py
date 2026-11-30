from __future__ import annotations

import time
import re
from collections import deque
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse


@dataclass
class CrawlConfig:
    url: str
    depth: int = 3
    allowed_domains: list[str] = field(default_factory=list)
    rate_limit: float = 0.5
    timeout: int = 20
    cookie: str | None = None
    header: dict[str, str] = field(default_factory=dict)
    block_list: list[str] = field(default_factory=lambda: [
        "delete", "logout", "log out", "sign out", "pay", "submit order", "purchase", "checkout", "destroy"
    ])
    max_pages: int = 500


def _domain(url: str) -> str:
    return urlparse(url).hostname or ""


def _normalize_url(url: str) -> str:
    parsed = urlparse(url)
    ignored = {"utm_source", "utm_medium", "utm_campaign", "fbclid", "gclid", "page", "p", "offset", "start"}
    query = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True) if key.lower() not in ignored]
    query_string = urlencode(query, doseq=True)
    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/") or "/"
    fragment = parsed.fragment if parsed.fragment.startswith("/") else ""
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, parsed.params, query_string, fragment))


def _node_id(kind: str, url: str, parent_id: str = "", ordinal: int = 0) -> str:
    import hashlib
    digest = hashlib.sha256(f"{kind}:{parent_id}:{url}:{ordinal}".encode("utf-8")).hexdigest()[:16]
    return f"{kind}-{digest}"


def _is_blocked(label: str, url: str, block_list: list[str]) -> bool:
    text = f"{label} {url}".lower()
    return any(word.lower() in text for word in block_list)


def _add_page_by_path(site: dict, page: dict) -> None:
    segments = [part for part in urlparse(page["url"]).path.split("/") if part]
    if not segments:
        site["children"].append(page)
        return
    parent = site
    current_path = ""
    for segment in segments:
        current_path += "/" + segment
        group_id = _node_id("area", f"{urlparse(page['url']).netloc}{current_path}", site["id"])
        group = next((child for child in parent["children"] if child.get("id") == group_id), None)
        if group is None:
            group_url = urlparse(page["url"])._replace(path=current_path, params="", query="", fragment="").geturl()
            group = {
                "id": group_id, "type": "area", "label": segment, "url": group_url,
                "tags": [], "reason": [], "children": [], "evidence": {"path": current_path},
            }
            parent["children"].append(group)
        parent = group
    parent["children"].append(page)


def collect(config: CrawlConfig) -> dict:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright is not installed") from exc

    root_url = _normalize_url(config.url)
    allowed = set(config.allowed_domains)
    allowed.add(_domain(root_url))
    queue = deque([(root_url, 0)])
    visited: set[str] = set()
    pages: list[dict] = []
    browser = None

    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(extra_http_headers=config.header)
            if config.cookie:
                for item in config.cookie.split(";"):
                    if "=" in item:
                        name, value = (part.strip() for part in item.split("=", 1))
                        context.add_cookies([{"name": name, "value": value, "url": root_url}])

            page = context.new_page()
            page_count = 0

            while queue and page_count < config.max_pages:
                url, depth = queue.popleft()
                url = _normalize_url(url)
                if url in visited or depth > config.depth or _domain(url) not in allowed:
                    continue
                visited.add(url)
                page_count += 1

                network_requests: list[str] = []

                def on_request(request):
                    if _domain(request.url) in allowed:
                        network_requests.append(request.url)

                try:
                    page.on("request", on_request)
                    response = page.goto(url, wait_until="domcontentloaded", timeout=config.timeout * 1000)
                    try:
                        page.wait_for_load_state("networkidle", timeout=min(config.timeout * 1000, 5000))
                    except Exception:
                        pass
                except Exception as exc:
                    page_node = {
                        "id": _node_id("page", url), "type": "page",
                        "label": url, "url": url, "tags": [], "reason": [], "children": [],
                        "evidence": {"error": str(exc)}, "action": {"type": "navigate", "target": url},
                    }
                    page.remove_listener("request", on_request)
                    _add_page_by_path({"id": "site-root", "children": pages}, page_node)
                    continue
                page.remove_listener("request", on_request)

                page_data = page.evaluate("""
                () => ({
                  title: document.title,
                  links: [...document.querySelectorAll('a[href]')].map(a => ({
                    text: (a.innerText || a.getAttribute('aria-label') || '').trim(),
                    href: a.href,
                    ariaExpanded: a.getAttribute('aria-expanded')
                  })).filter(x => x.href),
                  forms: [...document.forms].map(form => ({
                    action: form.action,
                    method: (form.method || 'get').toLowerCase(),
                    fields: [...form.elements].filter(e => e.name).map(e => ({
                      name: e.name, type: e.type, password: e.type === 'password', file: e.type === 'file'
                    })),
                    csrf: [...form.elements].some(e => /csrf|xsrf/i.test(e.name || ''))
                  })),
                  visibleElements: [...document.querySelectorAll('button,a,[role="button"],[aria-expanded],[aria-haspopup],.menu-toggle,.hamburger')]
                    .filter(e => {const r=e.getBoundingClientRect(); const s=getComputedStyle(e); return r.width>0 && r.height>0 && s.visibility!=="hidden" && s.display!=="none"})
                    .map(e => ({text:(e.innerText||e.getAttribute('aria-label')||'').trim(),tag:e.tagName.toLowerCase(),ariaExpanded:e.getAttribute('aria-expanded'),ariaHasPopup:e.getAttribute('aria-haspopup')})),
                  visibleText: document.body.innerText.slice(0,5000),
                  scripts: [...document.scripts].map(script => script.src || script.text).filter(Boolean),
                  route: location.href
                })
                """)

                page_children: list[dict] = []
                seen_urls: set[str] = set()
                link_evidence: list[dict] = []
                for link_index, link in enumerate(page_data.get("links", []), start=1):
                    href = _normalize_url(link.get("href"))
                    label = (link.get("text") or href).strip()
                    if not href or href in seen_urls or _domain(href) not in allowed:
                        continue
                    seen_urls.add(href)
                    if _is_blocked(label, href, config.block_list):
                        page_children.append({
                            "id": _node_id("blocked-link", href, _node_id("page", url), link_index),
                            "type": "menu_item", "label": label or href, "url": href,
                            "tags": ["blocked action"],
                            "reason": ["Not followed because the URL or label matches the safety block list"],
                            "children": [], "evidence": {"href": href, "followed": False},
                            "action": {"type": "not_followed", "target": href},
                        })
                        continue
                    link_evidence.append({"label": label, "url": href, "followed": depth < config.depth})
                    if href not in visited and depth < config.depth:
                        queue.append((href, depth + 1))

                hash_fragment = urlparse(page.url).fragment
                if hash_fragment.startswith("/"):
                    spa_url = _normalize_url(f"{url.split('#')[0]}#{hash_fragment}")
                    if spa_url not in visited and depth < config.depth:
                        queue.append((spa_url, depth + 1))
                for script in page_data.get("scripts", []):
                    if not isinstance(script, str):
                        continue
                    for route in re.findall(r"(?:path|route)\s*[:=]\s*['\"](/[^'\"]{1,160})['\"]", script):
                        route_url = _normalize_url(urlparse(url)._replace(path=route, params="", query="", fragment="").geturl())
                        if _domain(route_url) in allowed and route_url not in visited and depth < config.depth:
                            queue.append((route_url, depth + 1))
                    for route in re.findall(r"#(/[^'\"\s]{1,160})", script):
                        route_url = _normalize_url(url.split("#", 1)[0] + "#" + route)
                        if _domain(route_url) in allowed and route_url not in visited and depth < config.depth:
                            queue.append((route_url, depth + 1))

                for form_index, form in enumerate(page_data.get("forms", []), start=1):
                    form_url = _normalize_url(form.get("action") or url)
                    page_children.append({
                        "id": _node_id("form", form_url, _node_id("page", url), form_index), "type": "form",
                        "label": form_url, "url": form_url, "tags": [], "reason": [], "children": [],
                        "evidence": {"forms": [form]}, "action": {"type": "open_form", "target": form_url},
                    })
                if depth < config.depth:
                    candidates = page.locator('button, [role="button"], [aria-haspopup], [aria-expanded], .menu-toggle, .hamburger, button[aria-label*=menu i]')
                    for candidate_index in range(min(candidates.count(), 12)):
                        candidate = candidates.nth(candidate_index)
                        try:
                            info = candidate.evaluate("e => ({text:(e.innerText||'').trim(),label:e.getAttribute('aria-label')||'',title:e.getAttribute('title')||'',type:e.getAttribute('type')||'',insideForm:!!e.closest('form')})")
                            label = (info["text"] or info["label"] or info["title"]).strip()
                        except Exception:
                            continue
                        if not label or info["type"].lower() in {"submit", "reset"} or info["insideForm"]:
                            continue
                        if _is_blocked(label, "", config.block_list):
                            continue

                        before = page.evaluate("""
                        () => ({
                          visible: [...document.querySelectorAll('a,button,[role="menuitem"],li')].filter(e=>{const r=e.getBoundingClientRect();const s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=="none"&&s.visibility!=="hidden"}).map(e=>({tag:e.tagName.toLowerCase(),text:(e.getAttribute('aria-label')||e.getAttribute('title')||[...e.childNodes].filter(n=>n.nodeType===Node.TEXT_NODE).map(n=>n.textContent).join(' ').trim()).trim(),role:e.getAttribute('role')||'',href:e.href||'',expanded:e.getAttribute('aria-expanded')||''})),
                          dialogs: [...document.querySelectorAll('[role="dialog"], dialog')].filter(e=>getComputedStyle(e).display!=="none").length
                          ,route: location.href
                        })
                        """)
                        aria_before = candidate.get_attribute("aria-expanded")
                        click_requests: list[str] = []

                        def on_click_request(request):
                            if _domain(request.url) in allowed:
                                click_requests.append(request.url)

                        page.on("request", on_click_request)
                        try:
                            candidate.click(timeout=2000)
                            try:
                                page.wait_for_load_state("networkidle", timeout=3000)
                            except Exception:
                                page.wait_for_timeout(500)
                            after = page.evaluate("""
                            () => ({
                              visible: [...document.querySelectorAll('a,button,[role="menuitem"],li')].filter(e=>{const r=e.getBoundingClientRect();const s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=="none"&&s.visibility!=="hidden"}).map(e=>({tag:e.tagName.toLowerCase(),text:(e.getAttribute('aria-label')||e.getAttribute('title')||[...e.childNodes].filter(n=>n.nodeType===Node.TEXT_NODE).map(n=>n.textContent).join(' ').trim()).trim(),role:e.getAttribute('role')||'',href:e.href||'',expanded:e.getAttribute('aria-expanded')||''})),
                              dialogs: [...document.querySelectorAll('[role="dialog"], dialog')].filter(e=>getComputedStyle(e).display!=="none").length
                              ,route: location.href
                            })
                            """)
                        except Exception:
                            page.remove_listener("request", on_click_request)
                            continue
                        page.remove_listener("request", on_click_request)

                        before_visible = {(item.get("tag"), item.get("text"), item.get("role"), item.get("href")) for item in before["visible"]}
                        revealed = [item for item in after["visible"] if (item.get("tag"), item.get("text"), item.get("role"), item.get("href")) not in before_visible]
                        try:
                            aria_after = candidate.get_attribute("aria-expanded")
                        except Exception:
                            aria_after = None
                        changed = revealed or before["dialogs"] != after["dialogs"] or aria_before != aria_after or before.get("route") != after.get("route")
                        if before.get("route") != after.get("route") and _domain(after.get("route", "")) in allowed:
                            route_url = _normalize_url(after["route"])
                            link_evidence.append({"label": label, "url": route_url, "kind": "spa_route", "followed": True})
                            if route_url not in visited:
                                queue.append((route_url, depth + 1))

                        if changed:
                            revealed_links: list[dict] = []
                            menu_id = _node_id("menu", f"{url}:{label}", _node_id("page", url), candidate_index)
                            for revealed_index, item in enumerate(revealed[:20], start=1):
                                text = item.get("text")
                                if not text and not item.get("href"):
                                    continue
                                destination = _normalize_url(item["href"]) if item.get("href") else ""
                                blocked = bool(destination and _is_blocked(text or "", destination, config.block_list))
                                revealed_links.append({
                                    "id": _node_id("revealed", destination or text, menu_id, revealed_index),
                                    "type": "menu_item", "label": text or destination, "url": destination or None,
                                    "tags": ["blocked action"] if blocked else [],
                                    "reason": ["Not followed because it matches the safety block list"] if blocked else [],
                                    "children": [], "evidence": {"revealed_by": label, "href": destination or None, "followed": bool(destination and not blocked)},
                                    "action": {"type": "not_followed" if blocked else "navigate" if destination else "open_menu", "target": destination or None},
                                })
                                if destination and not blocked and _domain(destination) in allowed and depth < config.depth:
                                    queue.append((destination, depth + 1))
                            menu_node = {
                                "id": menu_id, "type": "menu",
                                "label": label, "url": page.url, "tags": [], "reason": [], "children": revealed_links,
                                "evidence": {"network_requests": list(dict.fromkeys(click_requests)), "aria_expanded": aria_after},
                                "action": {"type": "open_modal" if after["dialogs"] > before["dialogs"] else "open_menu", "target": page.url},
                            }
                            page_children.append(menu_node)

                        try:
                            page.goto(url, wait_until="domcontentloaded", timeout=config.timeout * 1000)
                        except Exception:
                            try:
                                page.goto(root_url, wait_until="domcontentloaded", timeout=config.timeout * 1000)
                            except Exception:
                                pass

                menu_urls = {
                    child.get("url")
                    for menu in page_children if menu.get("type") == "menu"
                    for child in menu.get("children", [])
                }
                page_children = [
                    child for child in page_children
                    if not (child.get("type") == "menu_item" and "blocked action" in child.get("tags", []) and child.get("url") in menu_urls)
                ]
                response_status = response.status if response else None
                page_node = {
                    "id": _node_id("page", url), "type": "page",
                    "label": page_data.get("title") or url, "url": url,
                    "tags": [], "reason": [], "children": page_children,
                    "evidence": {"status": response_status, "forms": page_data.get("forms", []), "inputs": page_data.get("visibleElements", []), "links": link_evidence, "network_requests": list(dict.fromkeys(network_requests)), "scripts": page_data.get("scripts", [])},
                    "action": {"type": "navigate", "target": url},
                }
                _add_page_by_path({"id": "site-root", "children": pages}, page_node)
                time.sleep(config.rate_limit)
        finally:
            if browser is not None:
                browser.close()

    return {
        "id": "site-root", "type": "site", "label": root_url,
        "url": root_url, "tags": [], "reason": [], "children": pages,
        "evidence": {"allowed_domains": sorted(allowed), "depth": config.depth, "max_pages": config.max_pages},
        "action": {"type": "navigate", "target": root_url},
    }
