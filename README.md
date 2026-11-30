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
meshmash https://example.test --depth 3 --domain example.test --out map.json
```

Use only against systems you own or have written permission to test. The CLI exports:

- `map.json` - classified node tree
- `map.html` - standalone D3 mind map
- `map.md` - Markdown outline

## Scope controls

- `--domain` may be repeated to allow additional domains
- `--depth` limits crawl depth
- `--rate-limit` controls delay between page visits
- `--cookie "name=value; name2=value2"` adds a session cookie
- `--header "Name: Value"` may be repeated
- `--block` adds dangerous click labels to the built-in block list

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
