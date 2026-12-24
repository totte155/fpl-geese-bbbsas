#!/usr/bin/env python3
"""Finds the longest runs of sticking with a player who kept returning nothing.

data.json only records differentials, so it can't answer this: a player the
opponent also owned that week isn't stored. This pulls each manager's actual
picks for every completed gameweek straight from the FPL API and writes
loyalty.json.

A "blank" is a gameweek where the player was STARTED (multiplier > 0) and
returned 2 points or fewer — FPL gives 1-2 just for appearing, so 2 or less
means they either didn't play or did nothing at all.
"""
import json
import sys
import time
from collections import defaultdict

import requests

BOOT = "https://fantasy.premierleague.com/api/bootstrap-static/"
LIVE = "https://fantasy.premierleague.com/api/event/{gw}/live/"
PICKS = "https://fantasy.premierleague.com/api/entry/{eid}/event/{gw}/picks/"
HEAD = {"User-Agent": "fpl-h2h-tracker/1.0"}
BLANK_AT = 2


def get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=HEAD, timeout=25)
            r.raise_for_status()
            return r.json()
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(3 * 2 ** i)
    raise last


def main():
    d = json.load(open("data.json", encoding="utf-8"))
    ids = d["entry_ids"]
    gws = [g["gw"] for g in d["gameweeks"]]

    boot = get(BOOT)
    names = {e["id"]: e["web_name"] for e in boot["elements"]}
    clubs = {t["id"]: t["short_name"] for t in boot["teams"]}
    club_of = {e["id"]: clubs.get(e["team"], "") for e in boot["elements"]}

    live_pts = {}
    for gw in gws:
        live_pts[gw] = {e["id"]: e["stats"]["total_points"]
                        for e in get(LIVE.format(gw=gw))["elements"]}
        time.sleep(0.25)
    print(f"live data for {len(live_pts)} gameweeks", file=sys.stderr)

    # manager -> element -> {gw: points}, starts only
    started = defaultdict(lambda: defaultdict(dict))
    for who, eid in ids.items():
        for gw in gws:
            try:
                picks = get(PICKS.format(eid=eid, gw=gw))["picks"]
            except Exception as exc:  # noqa: BLE001
                print(f"WARN {who} GW{gw}: {exc}", file=sys.stderr)
                continue
            for p in picks:
                if p.get("multiplier", 0) > 0:
                    started[who][p["element"]][gw] = live_pts[gw].get(p["element"], 0)
            time.sleep(0.2)
        print(f"{who}: {len(started[who])} players started", file=sys.stderr)

    runs = []
    for who, players in started.items():
        for el, by_gw in players.items():
            weeks = sorted(by_gw)
            best = cur = []
            for i, gw in enumerate(weeks):
                consecutive = i > 0 and gws.index(gw) == gws.index(weeks[i - 1]) + 1
                if by_gw[gw] <= BLANK_AT:
                    cur = (cur + [gw]) if (consecutive and cur) else [gw]
                    if len(cur) > len(best):
                        best = cur[:]
                else:
                    cur = []
            if len(best) >= 3:
                runs.append({
                    "manager": who,
                    "player": names.get(el, f"#{el}"),
                    "club": club_of.get(el, ""),
                    "length": len(best),
                    "gws": best,
                    "points": [by_gw[g] for g in best],
                    "total": sum(by_gw[g] for g in best),
                    "starts": len(by_gw),
                })

    runs.sort(key=lambda r: (-r["length"], r["total"]))

    # Also: most-started players with the worst return per start.
    workhorses = []
    for who, players in started.items():
        for el, by_gw in players.items():
            if len(by_gw) >= 8:
                tot = sum(by_gw.values())
                workhorses.append({
                    "manager": who, "player": names.get(el, f"#{el}"),
                    "club": club_of.get(el, ""), "starts": len(by_gw),
                    "total": tot, "per_start": round(tot / len(by_gw), 1),
                    "blanks": sum(1 for v in by_gw.values() if v <= BLANK_AT),
                })
    workhorses.sort(key=lambda w: (w["per_start"], -w["starts"]))

    out = {"blank_at": BLANK_AT, "gameweeks": gws,
           "runs": runs[:25], "workhorses": workhorses[:20]}
    json.dump(out, open("loyalty.json", "w"), indent=2, ensure_ascii=False)

    print(f"\nWrote loyalty.json — {len(runs)} runs of 3+")
    print("\nLONGEST RUNS OF STARTING A BLANKING PLAYER")
    for r in runs[:12]:
        print(f"  {r['manager']:8s} {r['player']:16s} {r['length']} GWs "
              f"{r['gws']} pts={r['points']} total={r['total']}")
    print("\nWORST RETURN PER START (8+ starts)")
    for w in workhorses[:10]:
        print(f"  {w['manager']:8s} {w['player']:16s} {w['starts']} starts, "
              f"{w['total']} pts, {w['per_start']}/start, {w['blanks']} blanks")


if __name__ == "__main__":
    main()
