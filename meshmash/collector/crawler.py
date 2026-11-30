from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from urllib.parse import urlparse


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
        "delete", "logout", "pay", "submit order", "purchase", "checkout"
    ])


def _domain(url: str) -> str:
    return urlparse(url).hostname or ""


def collect(config: CrawlConfig) -> dict:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright is not installed") from exc

    root_url = config.url
    allowed = set(config.allowed_domains)
    allowed.add(_domain(root_url))
    queue = deque([(root_url, 0)])
    visited: set[str] = set()
    children: list[dict] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(extra_http_headers=config.header)
        if config.cookie:
            for item in config.cookie.split(";"):
                if "=" in item:
                    name, value = (part.strip() for part in item.split("=", 1))
                    context.add_cookies([{"name": name, "value": value, "url": root_url}])

        page = context.new_page()

        while queue:
            url, depth = queue.popleft()
            if url in visited or depth > config.depth or _domain(url) not in allowed:
                continue
            visited.add(url)

            network_requests: list[str] = []
            page.on("request", lambda request: network_requests.append(request.url)
                    if _domain(request.url) in allowed else None)

            try:
                response = page.goto(url, wait_until="domcontentloaded", timeout=config.timeout * 1000)
                page.wait_for_timeout(300)
            except Exception as exc:
                children.append({
                    "id": f"page-{len(children)+1}", "type": "page", "label": url,
                    "url": url, "tags": [], "reason": [], "children": [],
                    "evidence": {"error": str(exc)}, "action": {"type": "navigate", "target": url},
                })
                continue

            page_data = page.evaluate("""
            () => ({
              title: document.title,
              links: [...document.querySelectorAll('a[href]')].map(a => ({
                text: (a.innerText || a.getAttribute('aria-label') || '').trim(),
                href: a.href
              })).filter(x => x.href),
              forms: [...document.forms].map(form => ({
                action: form.action,
                method: (form.method || 'get').toLowerCase(),
                fields: [...form.elements].filter(e => e.name).map(e => ({
                  name: e.name,
                  type: e.type,
                  password: e.type === 'password',
                  file: e.type === 'file'
                })),
                csrf: [...form.elements].some(e => /csrf|xsrf/i.test(e.name || ''))
              })),
              inputs: [...document.querySelectorAll('button, [role="button"], [aria-haspopup], [aria-expanded]')]
                .map(e => ({
                  text: (e.innerText || e.getAttribute('aria-label') || '').trim(),
                  role: e.getAttribute('role'),
                  tag: e.tagName.toLowerCase()
                })),
              scripts: [...document.scripts].map(script => script.src || script.text).filter(Boolean)
            })
            """)

            node_children: list[dict] = []
            seen_urls: set[str] = set()
            for link in page_data.get("links", []):
                href = link.get("href")
                label = (link.get("text") or href).strip()
                if href and _domain(href) in allowed and href not in seen_urls:
                    seen_urls.add(href)
                    node_children.append({
                        "id": f"link-{len(node_children)+1}", "type": "menu_item",
                        "label": label, "url": href,
                        "tags": [], "reason": [], "children": [],
                        "evidence": {"link": href}, "action": {"type": "navigate", "target": href},
                    })
                    if href not in visited and depth < config.depth:
                        queue.append((href, depth + 1))

            for form in page_data.get("forms", []):
                node_children.append({
                    "id": f"form-{len(node_children)+1}", "type": "form",
                    "label": form.get("action") or page_data.get("title") or url,
                    "url": form.get("action") or url, "tags": [], "reason": [], "children": [],
                    "evidence": {"forms": [form]}, "action": {"type": "open_form", "target": form.get("action")},
                })

            candidates = page.locator(
                'button, [role="button"], [aria-haspopup], [aria-expanded], '
                '.menu-toggle, .hamburger, button[aria-label*=menu i]'
            )
            if depth < config.depth:
                for index in range(min(candidates.count(), 12)):
                    candidate = candidates.nth(index)
                    try:
                        label = (candidate.inner_text(timeout=1000) or candidate.get_attribute("aria-label") or "button").strip()
                    except Exception:
                        label = "button"
                    if any(word in label.lower() for word in config.block_list):
                        continue

                    before = page.evaluate("""
                    () => ({links: [...document.querySelectorAll('a[href]')].map(a => a.href),
                             forms: [...document.forms].length,
                             dialogs: [...document.querySelectorAll('[role="dialog"]')].length})
                    """)
                    requests: list[str] = []
                    page.on("request", lambda request: requests.append(request.url)
                            if _domain(request.url) in allowed else None)
                    try:
                        candidate.click(timeout=2000)
                        page.wait_for_timeout(500)
                        after = page.evaluate("""
                        () => ({links: [...document.querySelectorAll('a[href]')].map(a => a.href),
                                 forms: [...document.forms].length,
                                 dialogs: [...document.querySelectorAll('[role="dialog"]')].length})
                        """)
                    except Exception:
                        continue

                    new_links = list(dict.fromkeys(
                        href for href in after["links"]
                        if href not in before["links"]
                    ))
                    changed = after["forms"] != before["forms"] or after["dialogs"] != before["dialogs"] or new_links
                    if changed:
                        click_children = [{
                            "id": f"revealed-{len(node_children)+index+1}",
                            "type": "menu_item", "label": href, "url": href,
                            "tags": [], "reason": [], "children": [],
                            "evidence": {"revealed_by": label},
                            "action": {"type": "navigate", "target": href},
                        } for index, href in enumerate(new_links)]
                        node_children.append({
                            "id": f"click-{len(node_children)+1}", "type": "menu",
                            "label": label, "url": page.url, "tags": [], "reason": [],
                            "children": click_children,
                            "evidence": {"network_requests": list(dict.fromkeys(requests))},
                            "action": {"type": "open_modal" if after["dialogs"] else "open_menu", "target": page.url},
                        })
                    page.goto(url, wait_until="domcontentloaded", timeout=config.timeout * 1000)

            response_status = response.status if response else None
            node = {
                "id": f"page-{len(children)+1}", "type": "page",
                "label": page_data.get("title") or url, "url": url,
                "tags": [], "reason": [], "children": node_children,
                "evidence": {
                    "status": response_status,
                    "forms": page_data.get("forms", []),
                    "inputs": page_data.get("inputs", []),
                    "network_requests": list(dict.fromkeys(network_requests)),
                },
                "action": {"type": "navigate", "target": url},
            }
            children.append(node)
            time.sleep(config.rate_limit)

        browser.close()

    return {
        "id": "site-root", "type": "site", "label": root_url,
        "url": root_url, "tags": [], "reason": [], "children": children,
        "evidence": {"allowed_domains": sorted(allowed), "depth": config.depth},
        "action": {"type": "navigate", "target": root_url},
    }
