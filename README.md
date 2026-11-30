# meshmash

**Automated functionality mapping for web application penetration testing.**

`meshmash` uses Playwright to crawl an authorised target, observe pages and interactions, classify functionality with transparent rules, and export an interactive mind map.

## Install

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
playwright install chromium
```

## Usage

```powershell
meshmash https://example.test --depth 3 --max-pages 200 --domain example.test --out results/map.json
```

Use only against systems you own or have written permission to test. The CLI exports:

- `map.json` - classified node tree
- `map.html` - self-contained offline HTML mind map with D3 embedded
- `map.md` - Markdown outline

`--out` accepts a JSON filename or a base path. For example, `--out results/site` writes `results/site.json`, `results/site.html`, and `results/site.md`.

## Sample

`samples/local-test.*` contains a map generated from a local-only fixture with a CSS-hidden menu, account routes, a login form, and a blocked sign-out link. Its host is anonymized as `example.test`; it is not a map of a live third-party site.

## Scope controls

- `--domain` may be repeated to allow additional domains
- `--depth` limits crawl depth
- `--max-pages` limits the total number of pages visited (default: 500)
- `--rate-limit` controls delay between page visits
- `--cookie "name=value; name2=value2"` adds a session cookie
- `--header "Name: Value"` may be repeated
- `--block` adds dangerous click labels to the built-in block list
- `--import-har traffic.har` merges in-scope request URLs from a HAR export
- `--import-katana katana.txt` merges in-scope URLs or JSON-lines from Katana
- `--import-proxy-json proxy.json` merges in-scope requests from supported Burp/ZAP JSON exports

Imported records are restricted to the target host plus explicitly allowed `--domain` values. Pagination parameters such as `page`, `offset`, and `start` are normalized to prevent unbounded crawl variants.

## Testing

```powershell
python -m pip install pytest
python -m pytest
```

## Limitations

- Classification is rule-based and may miss custom application logic or false-positive unusual labels.
- Block lists reduce risk but cannot prove an action is safe; review the scope and target before crawling.
- Dynamic applications can require manual authentication, session cookies, or route-specific setup.
- Single-page applications depend on observable network and DOM changes.
- Browser interaction is passive-first and does not submit forms or perform login automation by default.
- Imported traffic is filtered to configured domains, but data quality depends on the HAR, Katana, Burp, or ZAP export.
- This tool records observations and evidence; it does not perform vulnerability validation or exploitation.

## Future work

- AI-generated node descriptions
- AI-based clustering
- Smart form filling
- Business-logic flow detection
- Guest/user/admin role comparison
- Native Burp extension UI and traffic integration
- Browser extension collection
- Pentest report export
- Map change tracking
- OpenAPI/Swagger and documentation ingestion

## Ethics

Use meshmash only on systems you own or have explicit written authorization to test. Configure domains, depth, rate limits, maximum pages, and block lists before running it.
