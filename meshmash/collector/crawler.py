from __future__ import annotations

import time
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
    query = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True) if key.lower() not in {"utm_source", "utm_medium", "utm_campaign", "fbclid", "gclid"}]
    query_string = urlencode(query, doseq=True)
    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/") or "/"
    fragment = parsed.fragment if parsed.fragment.startswith("/") else ""
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, parsed.params, query_string, fragment))


def _node_id(kind: str, url: str, ordinal: int) -> str:
    import hashlib
    digest = hashlib.sha256(f"{kind}:{url}:{ordinal}".encode("utf-8")).hexdigest()[:12]
    return f"{kind}-{digest}"


def _is_blocked(label: str, url: str, block_list: list[str]) -> bool:
    text = f"{label} {url}".lower()
    return any(word.lower() in text for word in block_list)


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

                page.on("request", on_request)
                try:
                    response = page.goto(url, wait_until="networkidle", timeout=config.timeout * 1000)
                except Exception as exc:
                    page_node = {
                        "id": _node_id("page", url, page_count), "type": "page",
                        "label": url, "url": url, "tags": [], "reason": [], "children": [],
                        "evidence": {"error": str(exc)}, "action": {"type": "navigate", "target": url},
                    }
                    pages.append(page_node)
                    continue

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
                  scripts: [...document.scripts].map(script => script.src || script.text).filter(Boolean)
                })
                """)

                page_children: list[dict] = []
                seen_urls: set[str] = set()
                for link_index, link in enumerate(page_data.get("links", []), start=1):
                    href = _normalize_url(link.get("href"))
                    label = (link.get("text") or href).strip()
                    if not href or href in seen_urls or _domain(href) not in allowed:
                        continue
                    if _is_blocked(label, href, config.block_list):
                        continue
                    seen_urls.add(href)
                    page_children.append({
                        "id": _node_id("link", href, link_index), "type": "menu_item",
                        "label": label, "url": href, "tags": [], "reason": [], "children": [],
                        "evidence": {"link": href}, "action": {"type": "navigate", "target": href},
                    })
                    if href not in visited and depth < config.depth:
                        queue.append((href, depth + 1))

                hash_fragment = urlparse(page.url).fragment
                if hash_fragment.startswith("/"):
                    spa_url = _normalize_url(f"{url.split('#')[0]}#{hash_fragment}")
                    if spa_url not in visited and depth < config.depth:
                        queue.append((spa_url, depth + 1))

                for form_index, form in enumerate(page_data.get("forms", []), start=1):
                    form_url = _normalize_url(form.get("action") or url)
                    page_children.append({
                        "id": _node_id("form", form_url, form_index), "type": "form",
                        "label": form_url, "url": form_url, "tags": [], "reason": [], "children": [],
                        "evidence": {"forms": [form]}, "action": {"type": "open_form", "target": form_url},
                    })

                if depth < config.depth:
                    candidates = page.locator('button, [role="button"], [aria-haspopup], [aria-expanded], .menu-toggle, .hamburger, button[aria-label*=menu i]')
                    for candidate_index in range(min(candidates.count(), 12)):
                        candidate = candidates.nth(candidate_index)
                        try:
                            label = (candidate.inner_text(timeout=1000) or candidate.get_attribute("aria-label") or "button").strip()
                        except Exception:
                            label = "button"
                        if _is_blocked(label, "", config.block_list):
                            continue

                        before = page.evaluate("""
                        () => ({
                          visible: [...document.querySelectorAll('*')].filter(e=>{const r=e.getBoundingClientRect();const s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=="none"&&s.visibility!=="hidden"}).map(e=>({tag:e.tagName,text:(e.innerText||'').trim(),role:e.getAttribute('role'),expanded:e.getAttribute('aria-expanded'),dialog:e.getAttribute('role')==='dialog'})),
                          dialogs: [...document.querySelectorAll('[role="dialog"], dialog')].filter(e=>getComputedStyle(e).display!=="none").length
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
                              visible: [...document.querySelectorAll('*')].filter(e=>{const r=e.getBoundingClientRect();const s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=="none"&&s.visibility!=="hidden"}).map(e=>({tag:e.tagName,text:(e.innerText||'').trim(),role:e.getAttribute('role'),expanded:e.getAttribute('aria-expanded'),dialog:e.getAttribute('role')==='dialog'})),
                              dialogs: [...document.querySelectorAll('[role="dialog"], dialog')].filter(e=>getComputedStyle(e).display!=="none").length
                            })
                            """)
                        except Exception:
                            page.remove_listener("request", on_click_request)
                            continue
                        page.remove_listener("request", on_click_request)

                        before_visible = {(item.get("tag"), item.get("text"), item.get("role"), item.get("expanded"), item.get("dialog")) for item in before["visible"]}
                        revealed = [item for item in after["visible"] if (item.get("tag"), item.get("text"), item.get("role"), item.get("expanded"), item.get("dialog")) not in before_visible]
                        aria_after = candidate.get_attribute("aria-expanded")
                        changed = revealed or before["dialogs"] != after["dialogs"] or aria_before != aria_after

                        if changed:
                            revealed_links: list[dict] = []
                            for revealed_index, item in enumerate(revealed[:20], start=1):
                                text = item.get("text") or label
                                if not text:
                                    continue
                                revealed_links.append({
                                    "id": _node_id("revealed", f"{label}:{text}:{revealed_index}", revealed_index),
                                    "type": "menu_item", "label": text, "url": page.url,
                                    "tags": [], "reason": [], "children": [],
                                    "evidence": {"revealed_by": label},
                                    "action": {"type": "open_modal" if item.get("dialog") else "open_menu", "target": page.url},
                                })
                            menu_node = {
                                "id": _node_id("menu", f"{url}:{label}", candidate_index), "type": "menu",
                                "label": label, "url": page.url, "tags": [], "reason": [], "children": revealed_links,
                                "evidence": {"network_requests": list(dict.fromkeys(click_requests)), "aria_expanded": aria_after},
                                "action": {"type": "open_modal" if after["dialogs"] > before["dialogs"] else "open_menu", "target": page.url},
                            }
                            page_children.append(menu_node)

                        try:
                            page.goto(url, wait_until="networkidle", timeout=config.timeout * 1000)
                        except Exception:
                            try:
                                page.goto(root_url, wait_until="networkidle", timeout=config.timeout * 1000)
                            except Exception:
                                pass

                response_status = response.status if response else None
                page_node = {
                    "id": _node_id("page", url, page_count), "type": "page",
                    "label": page_data.get("title") or url, "url": url,
                    "tags": [], "reason": [], "children": page_children,
                    "evidence": {"status": response_status, "forms": page_data.get("forms", []), "inputs": page_data.get("visibleElements", []), "network_requests": list(dict.fromkeys(network_requests)), "scripts": page_data.get("scripts", [])},
                    "action": {"type": "navigate", "target": url},
                }
                pages.append(page_node)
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
