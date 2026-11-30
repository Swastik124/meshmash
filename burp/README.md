# Burp Suite integration

`meshmash_burp.py` is a Jython launcher for the meshmash CLI. It adds a `meshmash` tab to Burp Suite.

## Requirements

- Burp Suite with Jython support
- Python meshmash installed as a command-line tool
- Playwright Chromium installed
- Written authorization for the target

## Install

1. Install meshmash:

   ```powershell
   python -m pip install -e D:\Study\meshmash
   playwright install chromium
   ```

2. In Burp Suite, open `Extensions` > `Installed`.
3. Select `Python` or `Jython` as the extension type.
4. Add `burp/meshmash_burp.py`.

## Use

1. Enter an authorized target URL.
2. Add an extra domain only when that domain is explicitly in scope.
3. Choose a depth from 0 to 10.
4. Select `Run meshmash`.
5. Select `Open map` to view `map.html`.

The target is always added to the collector's allowed-domain scope. The extension does not submit forms or perform login automation.
