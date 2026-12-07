#!/usr/bin/env python3
"""
Rebuild index.html for the Eureka Water office TV.

Reads the board that the scheduled Claude tasks keep up to date in EWF Program
(custom tool "office-tv", record board/current) from its public read-only
address, drops it into template.html, and writes index.html. No business logic
lives here.

No key or secret is needed: /public/office-tv.json serves only the board, which
already holds nothing but names, dates, statuses and percentages, and is shown
on this public page anyway. EWF_BOARD_URL can override the address for testing.

(Until 7 Dec 2026 this read the Notion page "Eureka TV data". Notion is retired.)
"""

import json
import os
import sys
import urllib.error
import urllib.request

BOARD_URL = "https://ewf-program.dawn-mountain-c0eb.workers.dev/public/office-tv.json"
TEMPLATE = "template.html"
OUTPUT = "index.html"


def fetch_board():
    url = os.environ.get("EWF_BOARD_URL", "").strip() or BOARD_URL
    req = urllib.request.Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "eureka-tv-build",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        sys.exit("EWF Program returned HTTP %s for %s: %s" % (e.code, url, body))
    except (urllib.error.URLError, json.JSONDecodeError) as e:
        sys.exit("Could not read the board from %s: %s" % (url, e))

    # The public address returns the board itself. Also accept it wrapped the
    # way the signed-in API returns it ({"data": {"data": {...}}}).
    board = payload
    for _ in range(3):
        if isinstance(board, dict) and "jobs" not in board and isinstance(board.get("data"), dict):
            board = board["data"]
    if not isinstance(board, dict) or "jobs" not in board:
        sys.exit("EWF Program answered, but the response did not contain the board. Nothing built.")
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
