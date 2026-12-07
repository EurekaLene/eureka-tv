#!/usr/bin/env python3
"""
Rebuild index.html for the Eureka Water office TV.

Reads the board object that the scheduled Claude tasks keep up to date in
EWF Program (custom tool "office-tv", record board/current), drops it into
template.html, and writes index.html. No business logic lives here.

Needs one GitHub repository secret:
    EWF_API_KEY   EWF Program's AUTOMATION_KEY (the same key the scheduled
                  tasks use; kept in Lene's password manager and in Cloudflare)
EWF_BASE_URL can override the address for testing; it defaults to the live app.

(Until 7 Dec 2026 this read the Notion page "Eureka TV data". Notion is retired.)
"""

import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_BASE = "https://ewf-program.dawn-mountain-c0eb.workers.dev"
DOC_PATH = "/api/apps/custom-office-tv/doc?path=board/current"
TEMPLATE = "template.html"
OUTPUT = "index.html"


def fetch_board():
    base = (os.environ.get("EWF_BASE_URL", "").strip() or DEFAULT_BASE).rstrip("/")
    key = os.environ.get("EWF_API_KEY", "").strip()
    if not key:
        sys.exit("EWF_API_KEY is not set. Add it under Settings > Secrets and variables > Actions > Secrets.")

    # EWF Program accepts scheduled-task calls as "Authorization: Bearer <AUTOMATION_KEY>"
    # (see docs/scheduled-tasks.md in the ewf-program repo).
    req = urllib.request.Request(base + DOC_PATH, headers={
        "Authorization": "Bearer " + key,
        "Accept": "application/json",
        "User-Agent": "eureka-tv-build",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        if e.code in (401, 403):
            sys.exit("EWF Program refused the API key (HTTP %s). Check EWF_API_KEY and that it can read office-tv.\n%s" % (e.code, body))
        sys.exit("EWF Program returned HTTP %s: %s" % (e.code, body))
    except (urllib.error.URLError, json.JSONDecodeError) as e:
        sys.exit("Could not read EWF Program at %s: %s" % (base, e))

    # Accept the record wrapped the way the API returns it
    # ({"data": {"exists": true, "data": {...board...}}}) or a bare board.
    board = payload
    for _ in range(3):
        if isinstance(board, dict) and "jobs" not in board and isinstance(board.get("data"), dict):
            board = board["data"]
    if not isinstance(board, dict) or "jobs" not in board:
        sys.exit("EWF Program answered, but board/current did not contain the board. Nothing built.")
    return board


def main():
    data = fetch_board()

    # Fail before writing anything if something essential is missing, so a bad
    # refresh leaves the last working dashboard on the wall rather than a blank one.
    for key in ("generated", "jobs", "quotes", "today", "week"):
        if key not in data:
            sys.exit("The board is missing '%s'. Refusing to build." % key)

    # Optional sections: the template drops a screen from the rotation when empty.
    for key, empty in (("insurance", []), ("rego", []), ("riddle", {}), ("sales", {})):
        if not isinstance(data.get(key), type(empty)):
            print("Note: no '%s' in the board. That screen will be skipped this build." % key)
            data[key] = empty

    template = open(TEMPLATE, encoding="utf-8").read()
    if "/*__DATA__*/{}" not in template:
        sys.exit("template.html has lost its /*__DATA__*/ marker.")

    page = template.replace("/*__DATA__*/{}", json.dumps(data, ensure_ascii=False, indent=2))
    open(OUTPUT, "w", encoding="utf-8").write(page)
    print("Built %s (%d bytes), data generated %s" % (OUTPUT, len(page), data.get("generated")))


if __name__ == "__main__":
    main()
