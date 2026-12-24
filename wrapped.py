#!/usr/bin/env python3
"""Builds wrapped.html — the end-of-season review — from data.json.

Re-runnable: everything comes from the data, so running it again after the
final gameweek refreshes every number and headline.

    python wrapped.py [--data data.json] [--out wrapped.html]
"""
import argparse
import json
from collections import Counter, defaultdict

GEESE_C = "#1f8ef1"
SAUCE_C = "#d97706"
INK = "#0a1020"
PAPER = "#f2f5fb"


# --------------------------------------------------------------------- stats
def analyse(d):
    GEESE = d["teams"]["geese"]["players"]
    SAUCE = d["teams"]["bbbsas"]["players"]
    side_of = {**{p: "geese" for p in GEESE}, **{p: "bbbsas" for p in SAUCE}}
    gws = d["gameweeks"]

    P = {p: {"name": p, "side": side_of[p], "w": 0, "dr": 0, "l": 0, "pts": 0,
             "results": [], "weeks": [], "bench": 0, "caps": Counter(),
             "cap_blanks": 0, "margins": []} for p in GEESE + SAUCE}
    h2h = defaultdict(lambda: {"w": 0, "l": 0})
    weekly, fixtures = [], []

    for gw in gws:
        n = gw["gw"]
        for f in gw["fixtures"]:
            gp, bp, gs, bs = (f["geese_player"], f["bbbsas_player"],
                              f["geese_score"], f["bbbsas_score"])
            for me, opp, mine, theirs in ((gp, bp, gs, bs), (bp, gp, bs, gs)):
                r = P[me]
                r["pts"] += mine
                r["weeks"].append({"gw": n, "score": mine, "opp": opp})
                r["margins"].append(mine - theirs)
                if mine > theirs:
                    r["w"] += 1; r["results"].append("W"); h2h[(me, opp)]["w"] += 1
                elif mine < theirs:
                    r["l"] += 1; r["results"].append("L"); h2h[(me, opp)]["l"] += 1
                else:
                    r["dr"] += 1; r["results"].append("D")
                weekly.append({"gw": n, "player": me, "score": mine,
                               "opp": opp, "opp_score": theirs})
            fixtures.append({"gw": n, "geese": gp, "bbbsas": bp, "gs": gs,
                             "bs": bs, "margin": abs(gs - bs)})

            det = f.get("detail") or {}
            for key, who in (("geese", gp), ("bbbsas", bp)):
                blk = det.get(key) or {}
                if blk.get("chip") != "bboost":
                    P[who]["bench"] += blk.get("bench_points", 0) or 0
                c = blk.get("captain")
                if c:
                    P[who]["caps"][c["name"]] += 1
                    if c.get("haul", 0) <= 4:
                        P[who]["cap_blanks"] += 1

    def run(results, want):
        best = cur = 0; end = 0
        for i, x in enumerate(results):
            cur = cur + 1 if x == want else 0
            if cur > best:
                best, end = cur, i + 1
        return best, end

    for p, r in P.items():
        r["best"] = max(r["weeks"], key=lambda w: w["score"])
        r["avg"] = round(r["pts"] / len(r["weeks"]))
        r["wstreak"], r["wstreak_end"] = run(r["results"], "W")
        r["lstreak"], r["lstreak_end"] = run(r["results"], "L")
        opps = SAUCE if p in GEESE else GEESE
        r["nemesis"] = max(((o, h2h[(p, o)]) for o in opps),
                           key=lambda x: (x[1]["l"], -x[1]["w"]))
        r["bunny"] = max(((o, h2h[(p, o)]) for o in opps),
                         key=lambda x: (x[1]["w"], -x[1]["l"]))
        r["top_cap"] = r["caps"].most_common(1)[0] if r["caps"] else ("—", 0)

    rank = lambda side: sorted((P[p] for p in side),                     # noqa: E731
                               key=lambda r: (-r["w"], r["l"], -r["pts"]))

    played = len(gws)
    remaining = d["last_gameweek"] - played
    g_tot, b_tot = d["totals"]["geese"], d["totals"]["bbbsas"]
    lead = abs(g_tot - b_tot)

    clinch = None
    for g in gws:
        left = d["last_gameweek"] - g["gw"]
        if abs(g["cum_geese"] - g["cum_bbbsas"]) > left * 4:
            clinch = g["gw"]; break

    # The last gameweek on which the eventual winners were not ahead: the
    # point the season turned.
    turned = None
    for g in gws:
        if (g["cum_geese"] - g["cum_bbbsas"]) * (1 if g_tot > b_tot else -1) <= 0:
            turned = g["gw"]

    # Feast and famine: the highest and lowest scoring gameweeks overall.
    week_total = {g["gw"]: sum(f["geese_score"] + f["bbbsas_score"]
                               for f in g["fixtures"]) for g in gws}
    fat_gw = max(week_total, key=week_total.get)
    lean_gw = min(week_total, key=week_total.get)
    tons_that_lost = [w for w in weekly
                      if w["gw"] == fat_gw and w["score"] >= 100
                      and w["score"] < w["opp_score"]]

    # Captains that actively cost points.
    minus_caps = []
    same_cap = 0
    for g in gws:
        for f in g["fixtures"]:
            det = f.get("detail") or {}
            if det.get("same_captain"):
                same_cap += 1
            for key, who in (("geese", f["geese_player"]),
                             ("bbbsas", f["bbbsas_player"])):
                c = (det.get(key) or {}).get("captain") or {}
                if c and c.get("haul", 99) < 0:
                    minus_caps.append({"who": who, "name": c["name"],
                                       "haul": c["haul"], "gw": g["gw"]})

    # Defeats where their own bench outscored the margin. Note this does not
    # mean they would have won — the opponent had a bench too — so the page
    # only ever says the bench beat the margin.
    near = Counter()
    for g in gws:
        for f in g["fixtures"]:
            det = f.get("detail") or {}
            for key, who, mine, theirs in (
                    ("geese", f["geese_player"], f["geese_score"], f["bbbsas_score"]),
                    ("bbbsas", f["bbbsas_player"], f["bbbsas_score"], f["geese_score"])):
                blk = det.get(key) or {}
                if mine < theirs and (blk.get("bench_points") or 0) > theirs - mine:
                    near[who] += 1

    # Pairings one player owned outright.
    pair = defaultdict(lambda: [0, 0, 0])
    for g in gws:
        for f in g["fixtures"]:
            k = (f["geese_player"], f["bbbsas_player"])
            if f["winner"] == d["teams"]["geese"]["name"]: pair[k][0] += 1
            elif f["winner"] == d["teams"]["bbbsas"]["name"]: pair[k][2] += 1
            else: pair[k][1] += 1
    whitewash = [{"a": k[0], "b": k[1], "n": max(v[0], v[2]),
                  "winner": k[0] if v[0] > v[2] else k[1],
                  "loser": k[1] if v[0] > v[2] else k[0]}
                 for k, v in pair.items()
                 if max(v[0], v[2]) >= 4 and min(v[0], v[2]) == 0 and v[1] == 0]
    whitewash.sort(key=lambda x: -x["n"])

    league_caps = Counter()
    for r in P.values():
        league_caps.update(r["caps"])

    return {
        "P": P, "rank": rank, "GEESE": GEESE, "SAUCE": SAUCE,
        "played": played, "remaining": remaining, "last_gw": d["last_gameweek"],
        "g_tot": g_tot, "b_tot": b_tot, "lead": lead, "clinch": clinch,
        "turned": turned,
        "fat_gw": fat_gw, "lean_gw": lean_gw, "week_total": week_total,
        "tons_that_lost": tons_that_lost, "minus_caps": minus_caps,
        "same_cap": same_cap, "near": near, "whitewash": whitewash,
        "champ": "FPL Geese" if g_tot > b_tot else "Big Brexit Sauce",
        "champ_side": "geese" if g_tot > b_tot else "bbbsas",
        "total_points": sum(r["pts"] for r in P.values()),
        "fixture_count": len(fixtures),
        "top": sorted(weekly, key=lambda w: -w["score"])[0],
        "blowout": max(fixtures, key=lambda f: f["margin"]),
        "onepointers": [f for f in fixtures if f["margin"] == 1],
        "ties": [f for f in fixtures if f["margin"] == 0],
        "league_caps": league_caps.most_common(1)[0] if league_caps else ("—", 0),
        "cap_slots": len(fixtures) * 2,
        "cum": [{"gw": g["gw"], "g": g["cum_geese"], "b": g["cum_bbbsas"]} for g in gws],
        "sweeps": [g["gw"] for g in gws
                   if g["geese_points"] == 4 or g["bbbsas_points"] == 4],
    }


# ---------------------------------------------------------------- the chart
def race_svg(s, w=1000, h=420):
    rows = s["cum"]
    padL, padR, padT, padB = 56, 28, 28, 46
    top = max(2, rows[-1]["g"], rows[-1]["b"])
    n = len(rows)
    X = lambda i: padL + (i / max(1, n - 1)) * (w - padL - padR)     # noqa: E731
    Y = lambda v: padT + (1 - v / top) * (h - padT - padB)           # noqa: E731

    step = max(1, -(-top // 4))
    grid = "".join(
        f'<line x1="{padL}" y1="{Y(v):.1f}" x2="{w-padR}" y2="{Y(v):.1f}" '
        f'stroke="rgba(255,255,255,.14)" stroke-width="1"/>'
        f'<text x="{padL-12}" y="{Y(v)+6:.1f}" text-anchor="end" '
        f'fill="rgba(255,255,255,.5)" font-size="17">{v}</text>'
        for v in range(0, top + 1, step))

    every = 1 if n <= 12 else 2
    labels = "".join(
        f'<text x="{X(i):.1f}" y="{h-14}" text-anchor="middle" '
        f'fill="rgba(255,255,255,.5)" font-size="17">{r["gw"]}</text>'
        for i, r in enumerate(rows) if i % every == 0 or i == n - 1)

    def line(key, colour, delay):
        pts = " ".join(f"{X(i):.1f},{Y(r[key]):.1f}" for i, r in enumerate(rows))
        return (f'<polyline class="race" points="{pts}" fill="none" '
                f'stroke="{colour}" stroke-width="5" stroke-linecap="round" '
                f'stroke-linejoin="round" style="animation-delay:{delay}s"/>'
                f'<circle class="dot" cx="{X(n-1):.1f}" cy="{Y(rows[-1][key]):.1f}" '
                f'r="10" fill="{colour}" style="animation-delay:{delay+1.4}s"/>')

    mark = ""
    if s["clinch"]:
        i = next((j for j, r in enumerate(rows) if r["gw"] == s["clinch"]), None)
        if i is not None:
            at_end = i >= n - 2
            anchor = "end" if at_end else "middle"
            tx = X(i) - 8 if at_end else X(i)
            mark = (f'<line x1="{X(i):.1f}" y1="{padT}" x2="{X(i):.1f}" '
                    f'y2="{h-padB}" stroke="rgba(255,255,255,.35)" '
                    f'stroke-width="2" stroke-dasharray="7 7"/>'
                    f'<text x="{tx:.1f}" y="{padT-8}" text-anchor="{anchor}" '
                    f'fill="#fff" font-size="18" font-weight="700">won here</text>')

    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Cumulative '
            f'head-to-head points by gameweek">{grid}{labels}{mark}'
            f'{line("b", SAUCE_C, 0.1)}{line("g", GEESE_C, 0.1)}</svg>')


# ----------------------------------------------------------------- the page
def load_loyalty(path="loyalty.json"):
    """Optional: runs of starting a player who kept returning nothing.

    Produced by loyalty.py, which reads real squads from the FPL API —
    data.json only stores differentials, so it can't answer this on its own.
    """
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def loyalty_panel(L, P):
    if not L or not L.get("runs"):
        return ""
    top = L["runs"][0]
    c = GEESE_C if P[top["manager"]]["side"] == "geese" else SAUCE_C
    weeks = "".join(
        f'<li><span class="gw">gw {g}</span><b>{p}</b></li>'
        for g, p in zip(top["gws"], top["points"]))
    others = "".join(
        f'<li>{r["manager"]} and {r["player"]}<b>{r["length"]}</b>'
        f'<span>weeks, {r["total"]} points</span></li>'
        for r in L["runs"][1:4])
    worst = (L.get("workhorses") or [None])[0]
    worst_line = ""
    if worst:
        worst_line = (f'<p class="foot">Across the whole season the thinnest return '
                      f'belongs to {worst["manager"]}\u2019s {worst["player"]}: '
                      f'{worst["starts"]} starts for {worst["total"]} points, '
                      f'{worst["blanks"]} of them blanks.</p>')
    return f"""
  <section class="panel" style="--field:{c}">
    <p class="kicker">Blind loyalty</p>
    <h2 class="huge">{top['length']} weeks.<br>{top['total']} points.</h2>
    <p class="lede"><b>{top['manager']}</b> started <b>{top['player']}</b> every
      week from gameweek {top['gws'][0]} to {top['gws'][-1]}. This is what
      {top['player']} gave back.</p>
    <ul class="ticks">{weeks}</ul>
    <p class="kicker" style="margin-top:34px">Others who wouldn\u2019t let go</p>
    <ul class="scores">{others}</ul>
    {worst_line}
  </section>"""


def build(d, s):
    P, rank = s["P"], s["rank"]
    champ_c = GEESE_C if s["champ_side"] == "geese" else SAUCE_C
    champs = s["GEESE"] if s["champ_side"] == "geese" else s["SAUCE"]

    top = s["top"]; topr = P[top["player"]]
    topr_pos = [r["name"] for r in rank(s["GEESE"] if topr["side"] == "geese"
                                        else s["SAUCE"])].index(top["player"]) + 1
    bo = s["blowout"]
    bo_win = bo["geese"] if bo["gs"] > bo["bs"] else bo["bbbsas"]
    bo_lose = bo["bbbsas"] if bo["gs"] > bo["bs"] else bo["geese"]

    hottest = max(P.values(), key=lambda r: r["wstreak"])
    coldest = sorted(P.values(), key=lambda r: -r["lstreak"])
    worst_streak = coldest[0]["lstreak"]
    frozen = [r for r in coldest if r["lstreak"] == worst_streak]
    benched = max(P.values(), key=lambda r: r["bench"])

    # one-point wins, grouped by who kept pulling them off
    op_by = Counter(f["geese"] if f["gs"] > f["bs"] else f["bbbsas"]
                    for f in s["onepointers"])
    lucky = op_by.most_common(1)[0] if op_by else None

    # Captain who actively cost points
    mc = s["minus_caps"][0] if s["minus_caps"] else None
    minus_panel = ""
    if mc:
        sharers = sorted({m["who"] for m in s["minus_caps"]
                          if m["gw"] == mc["gw"] and m["name"] == mc["name"]})
        who_txt = (" and ".join(sharers) + " both" if len(sharers) == 2
                   else ", ".join(sharers[:-1]) + " and " + sharers[-1] + " all"
                   if len(sharers) > 2 else sharers[0])
        minus_panel = f"""
  <section class="panel dark">
    <p class="kicker">The armband at its worst</p>
    <p class="vast" style="color:{SAUCE_C}">{mc['haul']}</p>
    <p class="lede">{who_txt} handed the captaincy to <b>{mc['name']}</b> in
      gameweek {mc['gw']}. He finished the week on minus one. Doubled, that is
      {mc['haul']} — a captain who cost them points.</p>
  </section>"""

    # Feast and famine
    fat, lean = s["fat_gw"], s["lean_gw"]
    fat_t, lean_t = s["week_total"][fat], s["week_total"][lean]
    tons = s["tons_that_lost"]
    tons_line = ""
    if tons:
        names = ", ".join(sorted(t["player"] for t in tons))
        tons_line = (f'<p class="foot">{names} all passed 100 that week '
                     f'and all lost anyway.</p>')
    feast_panel = f"""
  <section class="panel dark">
    <p class="kicker">Feast and famine</p>
    <h2 class="huge">{fat_t:,} points<br>in one week</h2>
    <p class="lede">Gameweek {fat} was the best football any of you played.
      Gameweek {lean} produced {lean_t:,} between the eight of you — barely a
      third of it.</p>
    {tons_line}
  </section>"""

    # Bench that beat the margin
    bench_panel = ""
    if s["near"]:
        who, n = s["near"].most_common(1)[0]
        r = P[who]
        c = GEESE_C if r["side"] == "geese" else SAUCE_C
        bench_panel = f"""
  <section class="panel" style="--field:{c}">
    <p class="kicker">So close it hurt</p>
    <p class="vast">{n}</p>
    <p class="lede">{n} of <b>{who}</b>&rsquo;s {r['l']} defeats were by a smaller
      margin than their own bench scored that week.</p>
    <p class="foot">Not that it would have saved them — everyone had a bench.
      It just means the right eleven was sitting there each time.</p>
  </section>"""

    # A pairing someone never lost
    ww = s["whitewash"][0] if s["whitewash"] else None
    ww_panel = ""
    if ww:
        c = GEESE_C if P[ww["winner"]]["side"] == "geese" else SAUCE_C
        extra = ""
        if len(s["whitewash"]) > 1:
            o = s["whitewash"][1]
            extra = (f'<p class="foot">{o["winner"]} did the same to '
                     f'{o["loser"]}, {o["n"]}&ndash;0.</p>')
        ww_panel = f"""
  <section class="panel" style="--field:{c}">
    <p class="kicker">Owned</p>
    <h2 class="huge">{ww['winner']} {ww['n']}<br>{ww['loser']} 0</h2>
    <p class="lede">They met {ww['n']} times. {ww['loser']} never took a
      single one.</p>
    {extra}
  </section>"""

    cap_name, cap_n = s["league_caps"]
    cap_pct = round(cap_n / s["cap_slots"] * 100) if s["cap_slots"] else 0

    if s["turned"] and s["turned"] > 1:
        headline = f"Level at {s['turned']}.<br>Gone by {s['clinch'] or s['played']}."
        race_lede = (f"Big Brexit Sauce were still level after gameweek "
                     f"{s['turned']}. They never led again.")
    else:
        headline = "Ahead from<br>the first week"
        race_lede = "The lead changed hands exactly never."

    status = (f"Sealed in gameweek {s['clinch']}, with {s['remaining']} to play."
              if s["clinch"] and s["remaining"]
              else f"Sealed in gameweek {s['clinch']}." if s["clinch"]
              else f"Leading by {s['lead']} after {s['played']} gameweeks.")

    def card(r, i):
        c = GEESE_C if r["side"] == "geese" else SAUCE_C
        nem, nemrec = r["nemesis"]
        return f"""
      <article class="card">
        <div class="card-top">
          <span class="pos" style="color:{c}">{i}</span>
          <h3>{r['name']}</h3>
          <span class="wdl">{r['w']}<i>W</i> {r['dr']}<i>D</i> {r['l']}<i>L</i></span>
        </div>
        <dl>
          <div><dt>Points</dt><dd>{r['pts']:,}</dd></div>
          <div><dt>Average week</dt><dd>{r['avg']}</dd></div>
          <div><dt>Best week</dt><dd>{r['best']['score']}<small>gw {r['best']['gw']}</small></dd></div>
          <div><dt>Best run</dt><dd>{r['wstreak']}<small>{'win' if r['wstreak']==1 else 'wins'}</small></dd></div>
          <div><dt>Worst run</dt><dd>{r['lstreak']}<small>{'loss' if r['lstreak']==1 else 'losses'}</small></dd></div>
          <div><dt>Left on the bench</dt><dd>{r['bench']}</dd></div>
          <div class="wide"><dt>Least favourite opponent</dt>
            <dd class="sm">{nem} beat them {nemrec['l']} time{'' if nemrec['l']==1 else 's'}</dd></div>
          <div class="wide"><dt>Captained most</dt>
            <dd class="sm">{r['top_cap'][0]}, {r['top_cap'][1]} week{'' if r['top_cap'][1]==1 else 's'}</dd></div>
        </dl>
      </article>"""

    cards = "".join(card(r, i) for i, r in enumerate(
        sorted(P.values(), key=lambda r: (-r["w"], r["l"], -r["pts"])), 1))

    lucky_block = ""
    if lucky and lucky[1] >= 2:
        who, howmany = lucky
        c = GEESE_C if P[who]["side"] == "geese" else SAUCE_C
        games = "".join(
            f'<li>{f["geese"]} <b>{f["gs"]}–{f["bs"]}</b> {f["bbbsas"]}'
            f'<span>gameweek {f["gw"]}</span></li>'
            for f in s["onepointers"]
            if (f["geese"] if f["gs"] > f["bs"] else f["bbbsas"]) == who)
        lucky_block = f"""
  <section class="panel" style="--field:{c}">
    <p class="kicker">The margins</p>
    <h2 class="huge">{howmany} wins by a single point</h2>
    <p class="lede">Every one of them {who}'s. Nobody else in the league managed more than one.</p>
    <ul class="scores">{games}</ul>
  </section>"""

    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="theme-color" content="{INK}">
<title>Season Wrapped — FPL Geese vs Big Brexit Sauce</title>
<meta name="description" content="The 2026/27 head-to-head season in numbers.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Anton&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
  :root{{
    --ink:{INK}; --paper:{PAPER}; --geese:{GEESE_C}; --sauce:{SAUCE_C};
    --display:Anton,"Arial Narrow",sans-serif;
    --body:Inter,system-ui,-apple-system,sans-serif;
  }}
  *{{box-sizing:border-box;margin:0}}
  html{{scroll-behavior:smooth}}
  body{{background:var(--ink);color:var(--paper);font-family:var(--body);
    -webkit-font-smoothing:antialiased;line-height:1.5}}

  /* Each stat gets a whole screen and a flat field of colour. No cards here:
     the colour block is the container. */
  main{{scroll-snap-type:y mandatory;overflow-y:auto;height:100vh}}
  .panel{{scroll-snap-align:start;min-height:100vh;display:flex;
    flex-direction:column;justify-content:center;padding:84px 7vw;
    background:var(--field,var(--ink));position:relative}}
  .panel.dark{{--field:var(--ink)}}

  .kicker{{font-size:15px;font-weight:600;letter-spacing:.01em;opacity:.72;
    margin-bottom:14px}}
  .huge{{font-family:var(--display);font-weight:400;line-height:.86;
    font-size:clamp(52px,13vw,148px);letter-spacing:-.01em}}
  .vast{{font-family:var(--display);font-weight:400;line-height:.82;
    font-size:clamp(84px,26vw,300px);letter-spacing:-.02em;
    font-variant-numeric:tabular-nums}}
  .lede{{font-size:clamp(17px,2.4vw,22px);max-width:30ch;margin-top:22px;
    opacity:.88}}
  .foot{{font-size:15px;opacity:.7;margin-top:28px;max-width:38ch}}

  /* Hero */
  .hero{{--field:var(--ink)}}
  .hero .line{{font-family:var(--display);font-size:clamp(40px,9vw,104px);
    line-height:.9}}
  .scoreline{{display:flex;align-items:baseline;gap:clamp(14px,4vw,46px);
    margin:clamp(14px,3vw,26px) 0}}
  .scoreline span{{font-family:var(--display);
    font-size:clamp(90px,24vw,260px);line-height:.8;
    font-variant-numeric:tabular-nums}}
  .scoreline .dash{{font-size:clamp(56px,14vw,150px);opacity:.38;
    align-self:center;line-height:1}}
  .roster{{display:flex;flex-wrap:wrap;gap:10px 18px;margin-top:10px;
    font-size:clamp(17px,2.6vw,24px);font-weight:600}}
  .runnerup{{margin-top:30px;font-size:15px;opacity:.65}}

  /* Numbers row */
  .trio{{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(18px,5vw,56px);
    margin-top:30px}}
  .trio b{{font-family:var(--display);font-weight:400;display:block;
    font-size:clamp(40px,9vw,92px);line-height:.9;font-variant-numeric:tabular-nums}}
  .trio span{{font-size:14px;opacity:.75;display:block;margin-top:8px}}

  /* Chart */
  .chartwrap{{margin-top:26px;width:100%}}
  .chartwrap svg{{width:100%;height:auto}}
  .race{{stroke-dasharray:4000;stroke-dashoffset:4000}}
  .dot{{opacity:0}}
  .drawn .race{{animation:draw 1.6s cubic-bezier(.4,0,.2,1) forwards}}
  .drawn .dot{{animation:pop .3s ease forwards}}
  @keyframes draw{{to{{stroke-dashoffset:0}}}}
  @keyframes pop{{to{{opacity:1}}}}
  .legend{{display:flex;gap:24px;margin-top:16px;font-size:15px}}
  .legend i{{display:inline-block;width:22px;height:5px;border-radius:3px;
    margin-right:9px;vertical-align:middle}}

  /* Week-by-week return strip */
  .ticks{{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:10px;
    margin-top:26px}}
  .ticks li{{display:flex;flex-direction:column;align-items:center;gap:3px;
    min-width:66px;padding:11px 8px 9px;border:1px solid rgba(10,16,32,.28)}}
  .ticks .gw{{font-size:12px;opacity:.7}}
  .ticks b{{font-family:var(--display);font-weight:400;font-size:34px;
    line-height:1;font-variant-numeric:tabular-nums}}

  /* Score lists */
  .scores{{list-style:none;padding:0;margin-top:28px;display:flex;flex-direction:column;
    gap:12px;max-width:520px}}
  .scores li{{display:flex;align-items:baseline;gap:14px;
    border-top:1px solid rgba(255,255,255,.28);padding-top:11px;
    font-size:clamp(17px,2.6vw,21px)}}
  .scores b{{font-family:var(--display);font-weight:400;
    font-size:clamp(23px,4vw,32px);font-variant-numeric:tabular-nums}}
  .scores span{{margin-left:auto;font-size:14px;opacity:.72}}

  /* Player cards — the one place cards are right, because these are
     eight comparable records meant to be read side by side. */
  .cardwrap{{scroll-snap-align:start;padding:84px 7vw 100px;background:var(--ink)}}
  .cardwrap h2{{font-family:var(--display);font-weight:400;
    font-size:clamp(40px,8vw,84px);line-height:.9}}
  .cards{{display:grid;gap:14px;margin-top:30px;
    grid-template-columns:repeat(auto-fit,minmax(290px,1fr))}}
  .card{{border:1px solid rgba(242,245,251,.16);padding:20px 22px 18px}}
  .card-top{{display:flex;align-items:baseline;gap:12px;
    border-bottom:1px solid rgba(242,245,251,.16);padding-bottom:13px}}
  .pos{{font-family:var(--display);font-size:30px;line-height:1}}
  .card h3{{font-size:23px;font-weight:700;flex:1}}
  .wdl{{font-family:var(--display);font-size:23px;
    font-variant-numeric:tabular-nums;letter-spacing:.02em}}
  .wdl i{{font-style:normal;font-size:13px;opacity:.55;margin-right:4px}}
  .card dl{{display:grid;grid-template-columns:1fr 1fr;gap:13px 18px;margin-top:15px}}
  .card dl .wide{{grid-column:1/-1}}
  .card dt{{font-size:12.5px;opacity:.62;margin-bottom:2px}}
  .card dd{{font-family:var(--display);font-weight:400;font-size:27px;
    line-height:1;font-variant-numeric:tabular-nums}}
  .card dd small{{font-family:var(--body);font-size:12px;opacity:.6;
    margin-left:6px;font-weight:500}}
  .card dd.sm{{font-family:var(--body);font-size:14.5px;font-weight:500;
    line-height:1.35}}

  /* Close */
  .close{{--field:var(--ink);text-align:left}}
  .backlinks{{display:flex;flex-wrap:wrap;gap:10px;margin-top:34px}}
  .backlinks a{{color:var(--paper);text-decoration:none;font-size:15px;
    border:1px solid rgba(242,245,251,.3);border-radius:999px;padding:9px 17px}}
  .backlinks a:hover,.backlinks a:focus-visible{{background:rgba(242,245,251,.1)}}
  a:focus-visible,[tabindex]:focus-visible{{outline:3px solid var(--paper);
    outline-offset:3px}}

  /* Panels on a colour field use dark ink for contrast. */
  .panel[style*="--field:#1f8ef1"],.panel[style*="--field:#d97706"]{{color:#0a1020}}
  .panel[style*="--field:#1f8ef1"] .scores li,
  .panel[style*="--field:#d97706"] .scores li{{border-color:rgba(10,16,32,.3)}}

  @media (prefers-reduced-motion:reduce){{
    html{{scroll-behavior:auto}}
    .race{{stroke-dasharray:none;stroke-dashoffset:0;animation:none}}
    .dot{{opacity:1;animation:none}}
  }}
  @media (max-width:560px){{
    .trio{{grid-template-columns:1fr;gap:22px}}
    .trio b{{font-size:56px}}
    .panel{{padding:72px 8vw}}
  }}
</style>
</head>
<body>
<main>

  <section class="panel hero">
    <p class="kicker">The 2026/27 head-to-head season</p>
    <p class="line" style="color:{champ_c}">{s['champ']}</p>
    <p class="line">win the league</p>
    <div class="scoreline">
      <span style="color:{GEESE_C}">{s['g_tot']}</span>
      <span class="dash">–</span>
      <span style="color:{SAUCE_C}">{s['b_tot']}</span>
    </div>
    <div class="roster">{''.join(f'<span>{p}</span>' for p in champs)}</div>
    <p class="runnerup">{status}</p>
  </section>

  <section class="panel dark">
    <p class="kicker">What it took</p>
    <h2 class="huge">{s['played']} weeks,<br>{s['fixture_count']} head-to-heads</h2>
    <div class="trio">
      <div><b>{s['total_points']:,}</b><span>fantasy points scored between the eight of you</span></div>
      <div><b>{len(s['sweeps'])}</b><span>clean sweeps, where one side took all four</span></div>
      <div><b>{len(s['ties'])}</b><span>fixtures finished dead level</span></div>
    </div>
  </section>

  <section class="panel dark" id="race">
    <p class="kicker">How it was won</p>
    <h2 class="huge">{headline}</h2>
    <p class="lede">{race_lede}</p>
    <div class="chartwrap">{race_svg(s)}</div>
    <div class="legend">
      <span><i style="background:{GEESE_C}"></i>FPL Geese</span>
      <span><i style="background:{SAUCE_C}"></i>Big Brexit Sauce</span>
    </div>
  </section>

  <section class="panel" style="--field:{SAUCE_C if topr['side']=='bbbsas' else GEESE_C}">
    <p class="kicker">Highest score of the season</p>
    <p class="vast">{top['score']}</p>
    <p class="lede"><b>{top['player']}</b>, gameweek {top['gw']}, beating {top['opp']}
      who managed {top['opp_score']}.</p>
    <p class="foot">It did not set the tone. {top['player']} finished
      {topr['w']}&ndash;{topr['dr']}&ndash;{topr['l']},
      {topr_pos}{'st' if topr_pos==1 else 'nd' if topr_pos==2 else 'rd' if topr_pos==3 else 'th'}
      of four.</p>
  </section>
{lucky_block}
{loyalty_panel(load_loyalty(), P)}
{minus_panel}
{bench_panel}
  <section class="panel" style="--field:{GEESE_C if hottest['side']=='geese' else SAUCE_C}">
    <p class="kicker">Longest winning run</p>
    <p class="vast">{hottest['wstreak']}</p>
    <p class="lede"><b>{hottest['name']}</b> went {hottest['wstreak']} gameweeks
      without losing a head-to-head, up to gameweek {hottest['wstreak_end']}.</p>
  </section>

  <section class="panel dark">
    <p class="kicker">Longest losing run</p>
    <p class="vast" style="color:{SAUCE_C}">{worst_streak}</p>
    <p class="lede">{' and '.join(r['name'] for r in frozen)} both lost
      {worst_streak} in a row. {'Neither' if len(frozen)>1 else 'They'} won a
      single week in between.</p>
    <ul class="scores">
      {''.join(f'<li>{r["name"]}<b>{r["lstreak"]}</b><span>ending gameweek {r["lstreak_end"]}</span></li>' for r in coldest[:3])}
    </ul>
  </section>

  <section class="panel dark">
    <p class="kicker">Biggest hammering</p>
    <h2 class="huge">{bo['gs']}&ndash;{bo['bs']}</h2>
    <p class="lede"><b>{bo_win}</b> beat <b>{bo_lose}</b> by {bo['margin']} points
      in gameweek {bo['gw']} — the widest any fixture got all season.</p>
  </section>

  <section class="panel" style="--field:{GEESE_C if benched['side']=='geese' else SAUCE_C}">
    <p class="kicker">Points left on the bench</p>
    <p class="vast">{benched['bench']}</p>
    <p class="lede"><b>{benched['name']}</b> benched more points than anyone —
      an average of {round(benched['bench']/s['played'])} a week, sat watching.</p>
  </section>

  <section class="panel dark">
    <p class="kicker">The armband</p>
    <h2 class="huge">{cap_name} wore it<br>{cap_n} times</h2>
    <p class="lede">Out of {s['cap_slots']} captain picks across the league, that is
      {cap_pct}%. So much for differentials.</p>
    <p class="foot">In {s['same_cap']} of the {s['fixture_count']} head-to-heads
      both managers picked the same captain, so it cancelled out entirely.</p>
  </section>

{feast_panel}
{ww_panel}
  <div class="cardwrap">
    <h2>Everyone's season</h2>
    <div class="cards">{cards}</div>
  </div>

  <section class="panel close">
    <p class="kicker">That's the season</p>
    <h2 class="huge" style="color:{champ_c}">{s['champ']}<br>{s['g_tot']}&ndash;{s['b_tot']}</h2>
    <p class="lede">{'Four gameweeks left to play for pride.' if s['remaining'] else 'See you next season.'}</p>
    <div class="backlinks">
      <a href="index.html">Live dashboard</a>
      <a href="fixtures.html">Fixtures</a>
      <a href="stories.html">Season Story</a>
    </div>
  </section>

</main>
<script>
  // The chart draws itself when you reach it — the one bit of motion here,
  // because it shows the season actually happening.
  var race = document.getElementById('race');
  if (race && 'IntersectionObserver' in window) {{
    new IntersectionObserver(function (entries, obs) {{
      entries.forEach(function (e) {{
        if (e.isIntersecting) {{ e.target.classList.add('drawn'); obs.unobserve(e.target); }}
      }});
    }}, {{ threshold: 0.4 }}).observe(race);
  }} else if (race) {{ race.classList.add('drawn'); }}
</script>
</body>
</html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data.json")
    ap.add_argument("--out", default="wrapped.html")
    a = ap.parse_args()
    d = json.load(open(a.data, encoding="utf-8"))
    s = analyse(d)
    open(a.out, "w", encoding="utf-8").write(build(d, s))
    print(f"Wrote {a.out} — {s['played']} gameweeks, {s['champ']} "
          f"{s['g_tot']}–{s['b_tot']}, clinched GW{s['clinch']}.")


if __name__ == "__main__":
    main()
