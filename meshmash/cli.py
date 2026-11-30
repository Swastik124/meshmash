from __future__ import annotations

import argparse
import json
import sys


def main() -> int:
    parser = argparse.ArgumentParser(prog="meshmash", description="Map web application functionality")
    parser.add_argument("url", help="Target URL (only run on systems you own or are authorised to test)")
    parser.add_argument("--depth", type=int, default=3,
                        help="Link hops from the start page (0 = start page only)")
    parser.add_argument("--domain", action="append", dest="domains", default=[])
    parser.add_argument("--rate-limit", type=float, default=0.5, help="Seconds between page visits")
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--cookie")
    parser.add_argument("--header", action="append", default=[], help="Header in Name: Value format")
    parser.add_argument("--block", action="append", default=[], help="Additional dangerous click text")
    parser.add_argument("--max-pages", type=int, default=500, help="Maximum pages to crawl")
    parser.add_argument("--import-har", action="append", default=[], help="Merge a HAR file")
    parser.add_argument("--import-katana", action="append", default=[], help="Merge Katana URLs or JSON-lines")
    parser.add_argument("--import-proxy-json", action="append", default=[], help="Merge Burp or ZAP proxy JSON")
    parser.add_argument("--out", default="map.json")
    args = parser.parse_args()

    headers = {}
    for item in args.header:
        if ":" not in item:
            parser.error("--header must use Name: Value format")
        name, value = item.split(":", 1)
        headers[name.strip()] = value.strip()

    from .collector import (
        CrawlConfig, collect, import_har, import_katana,
        import_proxy_json, merge_imported_nodes,
    )
    from .classifier import classify_tree
    from .viewer import export_html, export_json, export_markdown

    config = CrawlConfig(
        url=args.url, depth=args.depth, allowed_domains=args.domains,
        rate_limit=args.rate_limit, timeout=args.timeout, cookie=args.cookie,
        header=headers, block_list=["delete", "logout", "log out", "sign out", "pay", "submit order", "purchase", "checkout", "destroy"] + args.block,
        max_pages=args.max_pages,
    )

    try:
        tree = collect(config)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    allowed_domains = set(args.domains)
    allowed_domains.add(__import__("urllib.parse", fromlist=["urlparse"]).urlparse(args.url).hostname or "")
    for har_path in args.import_har:
        tree = merge_imported_nodes(tree, import_har(har_path, allowed_domains))
    for katana_path in args.import_katana:
        tree = merge_imported_nodes(tree, import_katana(katana_path, allowed_domains))
    for proxy_path in args.import_proxy_json:
        tree = merge_imported_nodes(tree, import_proxy_json(proxy_path, allowed_domains))

    tree = classify_tree(tree)
    out_path = args.out if args.out.lower().endswith(".json") else f"{args.out}.json"
    base = out_path[:-5]
    export_json(tree, out_path)
    export_html(tree, f"{base}.html")
    export_markdown(tree, f"{base}.md")
    page_count = sum(1 for node in _walk(tree) if node.get("type") == "page")
    print(json.dumps({"pages": page_count, "nodes": sum(1 for _ in _walk(tree)), "output": out_path}, indent=2))
    return 0


def _walk(node: dict):
    yield node
    for child in node.get("children", []):
        yield from _walk(child)


if __name__ == "__main__":
    raise SystemExit(main())
