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

## Limitations and ethics

Rules do not infer custom application logic. The mapper records observations, not vulnerabilities. Destructive actions are not submitted; form submission and login automation are not performed by default.
