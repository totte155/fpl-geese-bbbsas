#!/usr/bin/env python3
"""Throwaway: find out which request headers the FPL API still accepts.

Run once from a GitHub runner, read the log, then delete this file.
"""
import requests

URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
ENTRY = "https://fantasy.premierleague.com/api/entry/4184094/history/"

CHROME = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

VARIANTS = {
    "current (custom UA)": {"User-Agent": "fpl-h2h-tracker/1.0"},
    "no headers at all": {},
    "chrome UA only": {"User-Agent": CHROME},
    "chrome UA + accept": {
        "User-Agent": CHROME,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-GB,en;q=0.9",
    },
    "full browser-ish": {
        "User-Agent": CHROME,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-GB,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Referer": "https://fantasy.premierleague.com/",
        "Origin": "https://fantasy.premierleague.com",
        "Connection": "keep-alive",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
    },
}

for name, headers in VARIANTS.items():
    for label, url in (("bootstrap", URL), ("entry", ENTRY)):
        try:
            r = requests.get(url, headers=headers, timeout=20)
            size = len(r.content)
            print(f"{name:24s} {label:10s} -> {r.status_code}  {size} bytes")
        except Exception as exc:  # noqa: BLE001
            print(f"{name:24s} {label:10s} -> EXC {type(exc).__name__}: {exc}")
