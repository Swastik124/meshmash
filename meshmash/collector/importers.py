from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse


def _node_for_url(url: str, source: str) -> dict:
    parsed = urlparse(url)
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
    return {
        "id": f"imported-{digest}",
        "type": "page",
        "label": parsed.path or url,
        "url": url,
        "tags": [],
        "reason": [],
        "children": [],
        "evidence": {"source": source, "network_requests": [url]},
        "action": {"type": "navigate", "target": url},
    }


def import_har(path: str | Path, allowed_domains: set[str] | None = None) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    nodes: dict[str, dict] = {}
    for entry in data.get("log", {}).get("entries", []):
        request = entry.get("request", {})
        url = request.get("url")
        if not url:
            continue
        if allowed_domains and (urlparse(url).hostname or "") not in allowed_domains:
            continue
        node = nodes.setdefault(url, _node_for_url(url, "HAR"))
        evidence = node["evidence"]
        evidence.setdefault("requests", []).append({
            "method": request.get("method", "GET"),
            "url": url,
            "headers": request.get("headers", []),
        })
    return list(nodes.values())


def import_katana(path: str | Path, allowed_domains: set[str] | None = None) -> list[dict]:
    nodes: dict[str, dict] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        url = line
        try:
            item = json.loads(line)
            url = item.get("url") or item.get("endpoint") or item.get("request", {}).get("endpoint")
        except json.JSONDecodeError:
            pass
        if url and (not allowed_domains or (urlparse(url).hostname or "") in allowed_domains):
            nodes.setdefault(url, _node_for_url(url, "Katana"))
    return list(nodes.values())


def import_proxy_json(path: str | Path, allowed_domains: set[str] | None = None) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    entries = data if isinstance(data, list) else data.get("requests") or data.get("site") or []
    nodes: dict[str, dict] = {}
    for item in entries:
        if not isinstance(item, dict):
            continue
        url = item.get("url") or item.get("uri") or item.get("host")
        if not url:
            continue
        if allowed_domains and (urlparse(url).hostname or "") not in allowed_domains:
            continue
        node = nodes.setdefault(url, _node_for_url(url, "Proxy export"))
        node["evidence"].setdefault("requests", []).append(item)
    return list(nodes.values())


def merge_imported_nodes(tree: dict, imported: list[dict]) -> dict:
    from .crawler import _add_page_by_path

    existing = {}

    def walk(node: dict) -> None:
        url = node.get("url")
        if url:
            existing[url] = node
        for child in node.get("children", []):
            walk(child)

    walk(tree)
    for node in imported:
        url = node.get("url")
        if url in existing:
            evidence = existing[url].setdefault("evidence", {})
            for key, value in node.get("evidence", {}).items():
                if key == "source":
                    sources = evidence.setdefault("sources", [])
                    if value not in sources:
                        sources.append(value)
                elif isinstance(value, list):
                    evidence.setdefault(key, []).extend(value)
        else:
            tree.setdefault("children", [])
            _add_page_by_path(tree, node)
            existing[url] = node
    return tree
