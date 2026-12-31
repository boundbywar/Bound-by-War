"""Bound by War site features: weekly movers, event prep pack, faction focus and the
enhanced Lists filters. Used by build_site.py and extras.render_site."""
import json, re, html, datetime as dt
from collections import Counter, defaultdict

E = html.escape
ROWS_FILE = "data/recent_lists.json"
MIN_GAMES = 100          # movers: ignore factions with fewer games than this
MIN_MATCH = 20           # matchups: thinner samples are shown as unreliable
COLS = ["player", "faction", "det", "mission", "event", "players", "date", "iso", "wk", "rec", "w", "l", "d"]


def jd(x): return json.dumps(x, ensure_ascii=False).replace("</", "<\\/")
def pct(x): return f"{x:.1f}%" if isinstance(x, (int, float)) else "–"
def pp(x): return ("+" if x > 0 else "") + f"{x:.1f}pp"
def slug(s): return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")
def det1(r): return (r.get("det") or "").split(" · ")[0].strip() or "Unknown"


def _load(p, d):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


# ----------------------------------------------------------------------------- shared data
def save_rows(rows):
    """Keep the parsed winning lists so the team-only rebuild can still draw Prep and Factions."""
    data = [[r.get(c, "") for c in COLS] for r in rows]
    with open(ROWS_FILE, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False)


def load_rows():
    return [dict(zip(COLS, x)) for x in _load(ROWS_FILE, [])]


def recent(rows): return [r for r in rows if r.get("wk") and r.get("wk") != "Earlier"]


# ----------------------------------------------------------------------------- movers
def movers(hist, view="al", min_games=MIN_GAMES, n=5):
    pts = [h for h in hist if view in h]
    if len(pts) < 2: return None
    a, b = pts[-2], pts[-1]
    ch = []
    for f, (wr, g) in b[view].items():
        if f in a[view] and g >= min_games and a[view][f][1] >= min_games:
            ch.append((f, round(wr - a[view][f][0], 1), wr, g))
    ch.sort(key=lambda x: -x[1])
    up = [c for c in ch if c[1] > 0][:n]
    down = [c for c in reversed(ch) if c[1] < 0][:n]
    la, lb = a.get("lists", {}), b.get("lists", {})
    share = []
    if la and lb:
        ta, tb = sum(la.values()) or 1, sum(lb.values()) or 1
        for f in set(la) | set(lb):
            share.append((f, round(100 * lb.get(f, 0) / tb - 100 * la.get(f, 0) / ta, 1)))
        share.sort(key=lambda x: -x[1])
    return {"from": a["date"], "to": b["date"], "up": up, "down": down, "all": ch,
            "share_up": [s for s in share if s[1] > 0][:3], "share_down": [s for s in reversed(share) if s[1] < 0][:3]}


MOVERS_CSS = ("/*movers*/.movers{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:14px}"
              ".movers ol{margin:0;padding-left:20px}.movers li{margin:4px 0;color:#b3aa9b;font-size:14px}"
              ".movers li b{color:#e6e0d3}.mv-up{color:#d0262d;font-family:'IBM Plex Mono',monospace}"
              ".mv-dn{color:#8a8176;font-family:'IBM Plex Mono',monospace}@media(max-width:700px){.movers{grid-template-columns:1fr}}")


def movers_html(m, link=True):
    if not m:
        return ('<section class="movers-box" id="movers"><h2>Movers this week</h2><p class="note" style="color:#b3aa9b">'
                'Movers appear once there are two weekly readings to compare. The next Wednesday rebuild adds one.</p></section>')
    li = lambda xs, cl: "".join(f'<li><b>{E(f)}</b> <span class="{cl}">{pp(c)}</span> to {pct(w)} <span style="color:#8a8176">({g:,} games)</span></li>' for f, c, w, g in xs) or '<li>None this week</li>'
    d = lambda s: dt.date.fromisoformat(s).strftime("%d %b")
    extra = ""
    if m["share_up"] or m["share_down"]:
        extra = ('<p class="src" style="margin-top:10px">Share of winning lists: '
                 + ", ".join(f"{E(f)} {pp(c)}" for f, c in m["share_up"] + m["share_down"]) + ".</p>")
    return (f'<section class="movers-box" id="movers"><h2>Movers this week</h2><p class="src">Win rate change, GTs + RTTs, '
            f'{d(m["from"])} to {d(m["to"])}. Factions with {MIN_GAMES}+ games both weeks.'
            + (' <a href="history.html">Full history</a>.' if link else "") + '</p>'
            f'<div class="movers"><div><h3>Rising</h3><ol>{li(m["up"], "mv-up")}</ol></div>'
            f'<div><h3>Falling</h3><ol>{li(m["down"], "mv-dn")}</ol></div></div>{extra}</section>')


def put_movers(page_html, block, before):
    """Insert or replace the movers block, idempotently."""
    s = page_html
    if "/*movers*/" not in s: s = s.replace("</style>", MOVERS_CSS + "\n</style>", 1)
    s = re.sub(r'<!--movers-->.*?<!--/movers-->', "", s, flags=re.S)
    blk = "<!--movers-->" + block + "<!--/movers-->"
    i = s.find(before)
    return s[:i] + blk + s[i:] if i >= 0 else s.replace("</body>", blk + "</body>", 1)


def discord_line(m):
    if not m or not (m["up"] or m["down"]): return ""
    parts = [f"📈 {f} {pp(c)}" for f, c, _, _ in m["up"][:3]] + [f"📉 {f} {pp(c)}" for f, c, _, _ in m["down"][:3]]
    return "\nMovers this week: " + ", ".join(parts)


# ----------------------------------------------------------------------------- field maths
def field(hist):
    """Latest win rates and the share of games each faction makes up (a proxy for who you'll meet)."""
    pts = [h for h in hist if "al" in h]
    if not pts: return {}, {}
    al = pts[-1]["al"]; tot = sum(g for _, g in al.values()) or 1
    return al, {f: g / tot for f, (_, g) in al.items()}


def expected_wr(army, by, share):
    m = by.get(army, {}); num = den = 0
    for f, s in share.items():
        r = m.get(f)
        if r and r.get("games", 0) >= 10: num += s * r["wr"]; den += s
    return (num / den, den) if den else (None, 0)


def threats(army, by, share, n=3):
    m = by.get(army, {}); out = []
    for f, r in m.items():
        if r.get("games", 0) >= MIN_MATCH and f in share: out.append((f, r["wr"], share.get(f, 0), share.get(f, 0) * (50 - r["wr"])))
    worst = sorted([x for x in out if x[3] > 0], key=lambda x: -x[3])[:n]
    best = sorted([x for x in out if x[1] > 50], key=lambda x: -(x[2] * (x[1] - 50)))[:n]
    return worst, best


def tier(wr):
    if wr is None: return "no data"
    return ("top tier" if wr >= 55 else "strong" if wr >= 52 else "balanced" if wr >= 48 else "struggling" if wr >= 45 else "bottom of the table")


# ----------------------------------------------------------------------------- shared page bits
FEAT_CSS = ("/*features*/.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:16px 0}"
       ".kpi{border:1px solid #2a2525;border-radius:3px;padding:12px}.kpi .v{font-family:'IBM Plex Mono',monospace;font-size:26px;color:#e6e0d3}"
       ".kpi .k{font-size:12px;color:#8a8176;font-family:'IBM Plex Mono',monospace}.kpi .s{font-size:13px;color:#b3aa9b}"
       ".insight{border-left:3px solid #d0262d;padding:4px 0 4px 14px;margin:14px 0;max-width:78ch}.insight p{margin:6px 0;color:#e6e0d3}"
       ".bar{height:8px;background:#d0262d;border-radius:2px}.barw{background:#2a2525;border-radius:2px;width:100%;min-width:80px}"
       ".pane[hidden]{display:none}.pill{display:inline-block;font-size:12px;border:1px solid #3e3636;border-radius:10px;padding:1px 8px;margin:2px;color:#b3aa9b}")


def bar(v, mx):
    w = 0 if not mx else max(2, round(100 * v / mx))
    return f'<div class="barw"><div class="bar" style="width:{w}%"></div></div>'


def table(head, rows, nums=()):
    th = "".join(f'<th{" class=num" if i in nums else ""}>{E(h)}</th>' for i, h in enumerate(head))
    tr = "".join("<tr>" + "".join(f'<td{" class=num" if i in nums else ""}>{c}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def list_rows(rs, n=8):
    rs = sorted(rs, key=lambda r: (-(r.get("w") or 0), r.get("l") or 0, -(r.get("players") or 0)))[:n]
    return table(["Date", "Player", "Detachment", "Event", "Players", "Record"],
                 [[E(r.get("date", "")), E(r.get("player", "")), E(r.get("det", "")), E(r.get("event", "")), r.get("players") or "", E(r.get("rec", ""))] for r in rs], nums=(4,))


def team_people(team, ent, faction):
    who = {m.get("name") or m.get("tag") or "" for m in team.get("members", []) if faction in (m.get("factions") or [])}
    who |= {g.get("player", "") for g in ent.get("game", []) if g.get("your army") == faction}
    who |= {l.get("player", "") for l in ent.get("list", []) if l.get("faction") == faction}
    return sorted(w for w in who if w)


def team_by_player(ent, faction):
    P = defaultdict(lambda: [0, 0, 0])
    for g in ent.get("game", []):
        if g.get("your army") != faction: continue
        r = g.get("result"); P[g.get("player", "?")][0 if r == "Win" else 1 if r == "Loss" else 2] += 1
    return P


def team_record(ent, faction):
    w = l = d = 0
    for g in ent.get("game", []):
        if g.get("your army") != faction: continue
        r = g.get("result"); w += r == "Win"; l += r == "Loss"; d += r == "Draw"
    return w, l, d


# ----------------------------------------------------------------------------- faction focus
def faction_insight(f, al, gt, prev, share, by, R, rank, nfac):
    """A few plain-English sentences built from the numbers for one faction."""
    s = []; wr = al.get(f, [None, 0])[0]; g = al.get(f, [None, 0])[1]
    if wr is not None:
        s.append(f"<strong>{E(f)}</strong> are <strong>{tier(wr)}</strong> right now: {pct(wr)} over {g:,} games, "
                 f"{rank}{'st' if rank == 1 else 'nd' if rank == 2 else 'rd' if rank == 3 else 'th'} of {nfac} factions.")
        if prev is not None:
            c = wr - prev
            s.append("That's steady on last week." if abs(c) < 0.5 else
                     f"That's {'up' if c > 0 else 'down'} {abs(c):.1f} points on last week, so they're {'trending up' if c > 0 else 'cooling off'}.")
        gw = gt.get(f, [None])[0]
        if gw is not None and abs(gw - wr) >= 1.5:
            s.append(f"They do {'better' if gw > wr else 'worse'} at GTs ({pct(gw)}), which suggests the faction "
                     + ("holds up against stronger, bigger fields." if gw > wr else "does its damage at smaller RTTs and gets found out at GTs."))
    fr = [r for r in R if r["faction"] == f]
    if fr:
        tot = len(R); dc = Counter(det1(r) for r in fr).most_common()
        top, n = dc[0]; conc = n / len(fr)
        s.append(f"They put up {len(fr)} of the {tot} winning lists in the last four weeks ({100 * len(fr) / tot:.1f}%).")
        if conc >= 0.6 and len(fr) >= 4:
            s.append(f"The community has settled on one build: <strong>{E(top)}</strong> is {100 * conc:.0f}% of their winning lists.")
        elif len(dc) >= 3:
            s.append(f"Their wins are spread across {len(dc)} detachments, led by <strong>{E(top)}</strong> ({n}), so there's more than one way to play them.")
        clean = sum(1 for r in fr if not r.get("l"))
        if clean: s.append(f"{clean} of those went undefeated.")
    elif wr is not None:
        s.append("They haven't put up a winning list in the last four weeks.")
    worst, best = threats(f, by, share)
    if worst:
        x = worst[0]; s.append(f"Biggest problem: <strong>{E(x[0])}</strong>. They win only {pct(x[1])} into them, and {E(x[0])} make up {100 * x[2]:.0f}% of games, so you'll meet them often.")
    if best:
        x = best[0]; s.append(f"Best common matchup: <strong>{E(x[0])}</strong> at {pct(x[1])}.")
    ew, cov = expected_wr(f, by, share)
    if ew is not None and cov > 0.5:
        s.append(f"Against the current field, the matchup tables point to an expected win rate of about <strong>{pct(ew)}</strong>.")
    return "".join(f"<p>{x}</p>" for x in s) or "<p>No data for this faction yet. It fills in after the next weekly rebuild.</p>"


def faction_pane(f, hist, al, gt, share, by, R, team, ent, ranks, news=None):
    pts = [h for h in hist if "al" in h and f in h["al"]]
    prev = pts[-2]["al"][f][0] if len(pts) >= 2 else None
    wr, g = al.get(f, [None, 0]); gw, gg = gt.get(f, [None, 0])
    fr = [r for r in R if r["faction"] == f]
    rank = ranks.get(f, 0)
    kpi = lambda k, v, sub="": f'<div class="kpi"><div class="k">{k}</div><div class="v">{v}</div><div class="s">{sub}</div></div>'
    chg = f"{pp(wr - prev)} on last week" if (wr is not None and prev is not None) else "first reading"
    tw, tl, td = team_record(ent, f)
    k = (kpi("WIN RATE, GTs + RTTs", pct(wr), chg) + kpi("WIN RATE, GTs ONLY", pct(gw), f"{gg:,} games" if gg else "")
         + kpi("RANK", f"{rank}/{len(ranks)}" if rank else "–", tier(wr)) + kpi("WINNING LISTS, 4 WEEKS", len(fr), f"{100 * len(fr) / max(1, len(R)):.1f}% of all")
         + kpi("FIELD SHARE", f"{100 * share.get(f, 0):.1f}%", f"{g:,} games") + (kpi("TEAM PRACTICE", f"{tw}-{tl}-{td}", "W-L-D") if tw + tl + td else ""))
    body = (f'<div class="kpis">{k}</div><div class="insight">{faction_insight(f, al, gt, prev, share, by, R, rank, len(ranks))}</div>')
    if len(pts) >= 2:
        body += f'<h3>Win rate history</h3><div class="fchart" data-f="{E(f)}" style="height:240px"></div>'
    dc = Counter(det1(r) for r in fr).most_common(8)
    if dc:
        mx = dc[0][1]
        body += "<h3>Winning detachments</h3>" + table(["Detachment", "Lists", "", "Undefeated"],
            [[E(d), n, bar(n, mx), sum(1 for r in fr if det1(r) == d and not r.get("l"))] for d, n in dc], nums=(1, 3))
    mc = Counter(r.get("mission") for r in fr if r.get("mission")).most_common()
    if mc:
        body += '<h3>Missions they win on</h3><p>' + "".join(f'<span class="pill">{E(m)} · {n}</span>' for m, n in mc) + "</p>"
    m = by.get(f, {})
    ok = {o: r for o, r in m.items() if r.get("games", 0) >= MIN_MATCH}
    if ok:
        srt = sorted(ok, key=lambda o: -ok[o]["wr"])
        row = lambda o: [E(o), f'<span class="{"good" if ok[o]["wr"] >= 55 else "bad" if ok[o]["wr"] <= 45 else ""}">{pct(ok[o]["wr"])}</span>', ok[o]["games"], f'{100 * share.get(o, 0):.1f}%']
        body += ('<div class="grid"><div><h3>Best matchups</h3>' + table(["Opponent", "Win rate", "Games", "Field"], [row(o) for o in srt[:5]], nums=(1, 2, 3))
                 + '</div><div><h3>Worst matchups</h3>' + table(["Opponent", "Win rate", "Games", "Field"], [row(o) for o in srt[::-1][:5]], nums=(1, 2, 3)) + '</div></div>'
                 + f'<p class="src">Opponents with {MIN_MATCH}+ games. Field = share of all games that opponent plays. <a href="matchups.html">Full matchup table</a>.</p>')
    body += faction_news_html(f, news)
    if fr:
        body += "<h3>Best recent winning lists</h3>" + list_rows(fr) + f'<p class="src"><a href="lists.html#faction={E(f)}">See every {E(f)} list on the Lists tab</a>.</p>'
    people = team_people(team, ent, f)
    tp = team_by_player(ent, f)
    if people or tp:
        rws = []
        for p in sorted(set(people) | set(tp), key=lambda p: -sum(tp.get(p, [0, 0, 0]))):
            w, l, d = tp.get(p, [0, 0, 0]); n = w + l + d; wr = 100 * (w + 0.5 * d) / n if n else None
            cl = "" if wr is None else "good" if wr >= 55 else "bad" if wr <= 45 else ""
            rws.append([E(p), n, f"{w}-{l}-{d}" if n else "–", f'<span class="{cl}">{wr:.0f}%</span>' if wr is not None else "–"])
        body += ("<h3>On the team</h3>" + table(["Player", "Games", "W-L-D", "Win %"], rws, nums=(1, 2, 3))
                 + '<p class="src">Practice games logged with this army on the Team page.</p>')
    return f'<div class="pane" data-f="{E(f)}" hidden>{body}</div>'


def render_factions(X, hist, mdata, team, ent, state, today):
    al_pts = [h for h in hist if "al" in h]
    al = al_pts[-1]["al"] if al_pts else {}
    gt = al_pts[-1].get("gt", {}) if al_pts else {}
    _, share = field(hist)
    by = mdata.get("by", {})
    R = recent(load_rows())
    facs = sorted(set(X.SLUG_NAMES.values()) | set(al))
    ranks = {f: i + 1 for i, f in enumerate(sorted(al, key=lambda f: -al[f][0]))}
    tf = X.team_factions(team, ent)
    opts = ""
    if tf: opts += '<optgroup label="Team armies">' + "".join(f'<option value="{E(f)}">{E(f)}</option>' for f in tf) + "</optgroup>"
    opts += '<optgroup label="All factions">' + "".join(f'<option value="{E(f)}">{E(f)}</option>' for f in facs) + "</optgroup>"
    news = _load("data/news.json", {})
    panes = "".join(faction_pane(f, hist, al, gt, share, by, R, team, ent, ranks, news) for f in facs)
    series = {f: [[h["date"], h["al"][f][0]] for h in al_pts if f in h["al"]] for f in facs}
    first = tf[0] if tf else (min(ranks, key=ranks.get) if ranks else facs[0])
    body = (f'<style>{FEAT_CSS}</style><section><div class="controls"><label for="fsel" class="src">Faction</label><select id="fsel">{opts}</select>'
            '<button class="btn" id="fcopy" type="button">Copy link</button></div>' + panes
            + '<p class="src">Built from Listhammer win rates (last 4 weeks), matchup tables and the winning lists of the last four weeks. '
              'Insights are worked out from those numbers every Wednesday.</p></section>')
    code = ("const S=" + jd(series) + ",FIRST=" + jd(first) + ";let ch;"
            "const sel=document.getElementById('fsel');"
            "function show(f){document.querySelectorAll('.pane').forEach(p=>p.hidden=p.dataset.f!==f);sel.value=f;"
            "history.replaceState(null,'','#'+encodeURIComponent(f));"
            "const el=document.querySelector('.pane[data-f=\"'+CSS.escape(f)+'\"] .fchart');"
            "if(el&&window.Highcharts){if(ch)ch.destroy();ch=Highcharts.chart(el,{chart:{type:'line'},xAxis:{type:'datetime'},yAxis:{labels:{format:'{value}%'},"
            "plotLines:[{value:50,width:1,color:C.text2}]},legend:{enabled:false},series:[{name:f,color:C.red,data:(S[f]||[]).map(p=>[Date.parse(p[0]),p[1]])}],"
            "tooltip:{valueSuffix:'%'}});}}"
            "sel.onchange=()=>show(sel.value);"
            "document.getElementById('fcopy').onclick=()=>navigator.clipboard&&navigator.clipboard.writeText(location.href);"
            "const h=decodeURIComponent(location.hash.slice(1));show(S[h]!==undefined||document.querySelector('.pane[data-f=\"'+CSS.escape(h)+'\"]')?h:FIRST);")
    lede = "Pick any faction for a deep dive: where it sits in the meta, which builds are winning, its best and worst matchups, and what that means at the table."
    return X.page("factions.html", "Faction focus", "Faction <b>focus</b>", lede, body + X.chart_js(code), state, today, charts=True)


# ----------------------------------------------------------------------------- event prep pack
def _key(s): return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def render_prep(X, hist, mdata, events, team, ent, state, today):
    al, share = field(hist)
    by = mdata.get("by", {})
    R = recent(load_rows())
    tf = X.team_factions(team, ent)
    ev = sorted([e for e in events if "40k" in e.get("tags", []) and e.get("end", e.get("date", "")) >= today.isoformat()], key=lambda e: e["date"])
    going = defaultdict(set)
    for s in ent.get("signup", []):
        for k in (_key(s.get("event link")), _key(s.get("event name"))):
            if k: going[k].add(s.get("player", ""))
    ev_opts, ev_panes, default_ev = "", "", ""
    for i, e in enumerate(ev[:400]):
        who = sorted((going.get(_key(e.get("link")), set()) | going.get(_key(e.get("name")), set())) - {""})
        if who and not default_ev: default_ev = str(i)
        d = dt.date.fromisoformat(e["date"]); days = (d - today).days
        ev_opts += f'<option value="{i}">{E(d.strftime("%d %b"))} · {E(e["name"])}{" ★" if who else ""}</option>'
        armies = sorted({f for p in who for f in [g.get("your army") for g in ent.get("game", []) if g.get("player") == p]
                         + [l.get("faction") for l in ent.get("list", []) if l.get("player") == p]
                         + [x for m in team.get("members", []) if (m.get("name") or m.get("tag")) == p for x in m.get("factions", [])] if f})
        ev_panes += (f'<div class="pane ev" data-i="{i}" hidden><div class="kpis">'
                     f'<div class="kpi"><div class="k">DATE</div><div class="v">{E(d.strftime("%a %d %b"))}</div><div class="s">{"today" if days == 0 else f"in {days} days"}</div></div>'
                     f'<div class="kpi"><div class="k">VENUE</div><div class="s" style="color:#e6e0d3;font-size:15px">{E(e.get("venue", ""))}</div><div class="s">{E(e.get("reg", ""))}{" · " + E(e["status"]) if e.get("status") else ""}</div></div>'
                     f'<div class="kpi"><div class="k">TEAM GOING</div><div class="s" style="color:#e6e0d3;font-size:15px">{E(", ".join(who)) if who else "Nobody yet"}</div>'
                     f'<div class="s">{("Armies: " + E(", ".join(armies))) if armies else ""}</div></div></div>'
                     + (f'<p><a class="btn" href="{E(e["link"])}" target="_blank" rel="noopener">Event page</a></p>' if e.get("link") else "")
                     + f'<span class="armies" data-a="{E(jd(armies))}"></span></div>')
    if not ev:
        ev_panes = '<p class="empty">No upcoming events yet. They appear after the weekly rebuild reads Listhammer\'s event finder.</p>'
    # likely field
    top_share = sorted(share.items(), key=lambda x: -x[1])[:12]
    wl = Counter(r["faction"] for r in R); tot = max(1, len(R))
    mx = top_share[0][1] if top_share else 0
    field_html = ("<h2>The likely field</h2>" + (table(["Faction", "Share of games", "", "Win rate", "Winning lists"],
                  [[f'<a href="factions.html#{E(f)}">{E(f)}</a>', f"{100 * s:.1f}%", bar(s, mx), pct(al.get(f, [None])[0]), f"{wl.get(f, 0)} ({100 * wl.get(f, 0) / tot:.0f}%)"] for f, s in top_share], nums=(1, 3, 4))
                  if top_share else '<p class="empty">Field data appears after the first weekly rebuild.</p>')
                  + '<p class="src">Listhammer doesn\'t publish who has entered each event, so this is the current meta: how often each faction is played (share of games, last 4 weeks) and how many winning lists it put up in the last four weeks.</p>')
    # per-army prep
    facs = sorted(set(X.SLUG_NAMES.values()) | set(al))
    a_opts = ""
    if tf: a_opts += '<optgroup label="Team armies">' + "".join(f'<option value="{E(f)}">{E(f)}</option>' for f in tf) + "</optgroup>"
    a_opts += '<optgroup label="All factions">' + "".join(f'<option value="{E(f)}">{E(f)}</option>' for f in facs) + "</optgroup>"
    a_panes = ""
    for f in facs:
        ew, cov = expected_wr(f, by, share); worst, best = threats(f, by, share)
        row = lambda x: [f'<a href="factions.html#{E(x[0])}">{E(x[0])}</a>', pct(x[1]), f"{100 * x[2]:.1f}%"]
        tips = []
        if worst: tips.append(f"Plan your list around <strong>{E(worst[0][0])}</strong>: they're common and you win {pct(worst[0][1])} into them.")
        if len(worst) > 1: tips.append(f"Also practise into {', '.join(E(w[0]) for w in worst[1:])}.")
        if best: tips.append(f"You should be favoured into {', '.join(E(b[0]) for b in best)}.")
        fr = [r for r in R if r["faction"] == f]
        if fr:
            d, n = Counter(det1(r) for r in fr).most_common(1)[0]
            tips.append(f"The winning build right now is <strong>{E(d)}</strong> ({n} of {len(fr)} winning lists).")
        a_panes += (f'<div class="pane ar" data-f="{E(f)}" hidden><h2>Prep for {E(f)}</h2><div class="kpis">'
                    f'<div class="kpi"><div class="k">EXPECTED WIN RATE VS THIS FIELD</div><div class="v">{pct(ew)}</div><div class="s">{tier(ew)}{f" · matchups cover {100 * cov:.0f}% of the field" if ew is not None else ""}</div></div>'
                    f'<div class="kpi"><div class="k">OVERALL WIN RATE</div><div class="v">{pct(al.get(f, [None])[0])}</div><div class="s">GTs + RTTs, 4 weeks</div></div></div>'
                    + (f'<div class="insight">{"".join(f"<p>{t}</p>" for t in tips)}</div>' if tips else "")
                    + '<div class="grid"><div><h3>Biggest threats</h3>' + (table(["Opponent", "Your win rate", "Field"], [row(x) for x in worst], nums=(1, 2)) if worst else '<p class="empty">No matchup data yet.</p>')
                    + '</div><div><h3>Best matchups</h3>' + (table(["Opponent", "Your win rate", "Field"], [row(x) for x in best], nums=(1, 2)) if best else '<p class="empty">No matchup data yet.</p>') + '</div></div>'
                    + ("<h3>Recent winning lists to borrow from</h3>" + list_rows(fr, 6) if fr else "")
                    + f'<p class="src"><a href="factions.html#{E(f)}">Full {E(f)} faction focus</a>.</p></div>')
    body = (f'<style>{FEAT_CSS}</style><section><div class="controls"><label for="esel" class="src">Event</label><select id="esel">{ev_opts or "<option>No events yet</option>"}</select>'
            f'<label for="asel" class="src">Army</label><select id="asel">{a_opts}</select><button class="btn" id="pcopy" type="button">Copy link</button></div>'
            f'{ev_panes}<p class="src">★ = team members signed up. Add yourself with the "I\'m going" form on the Team page.</p></section>'
            f'<section>{field_html}</section><section>{a_panes}</section>')
    first_a = tf[0] if tf else (max(share, key=share.get) if share else facs[0])
    code = ("<script>(function(){const es=document.getElementById('esel'),asl=document.getElementById('asel');"
            "function upd(push){document.querySelectorAll('.pane.ev').forEach(p=>p.hidden=p.dataset.i!==es.value);"
            "document.querySelectorAll('.pane.ar').forEach(p=>p.hidden=p.dataset.f!==asl.value);"
            "const q=new URLSearchParams();q.set('event',es.value);q.set('army',asl.value);history.replaceState(null,'','?'+q);}"
            "es.onchange=()=>{const p=document.querySelector('.pane.ev[data-i=\"'+es.value+'\"] .armies');"
            "if(p){try{const a=JSON.parse(p.dataset.a);if(a.length&&[...asl.options].some(o=>o.value===a[0]))asl.value=a[0];}catch(e){}}upd();};"
            "asl.onchange=()=>upd();document.getElementById('pcopy').onclick=()=>navigator.clipboard&&navigator.clipboard.writeText(location.href);"
            "const q=new URLSearchParams(location.search);"
            f"es.value=q.get('event')||{jd(default_ev or '0')};"
            f"asl.value=[...asl.options].some(o=>o.value===q.get('army'))?q.get('army'):{jd(first_a)};"
            "if(!q.get('army')&&!q.get('event'))es.onchange();else upd();})();</script>")
    n_team = sum(1 for e in ev if going.get(_key(e.get("link"))) or going.get(_key(e.get("name"))))
    lede = (f"Pick an event and an army to get the likely field, your expected win rate into it, the threats to practise against and the lists that are winning. "
            + (f"<strong>{n_team} upcoming event{'s' if n_team != 1 else ''}</strong> have team members signed up." if n_team else ""))
    return X.page("prep.html", "Event prep", "Event <b>prep pack</b>", lede, body + code, state, today)


# ----------------------------------------------------------------------------- lists page
LISTS_CSS = ("/*lists2*/.l2 .controls select,.l2 .controls input{max-width:220px}.l2 th[data-k]{cursor:pointer;user-select:none}"
             ".l2 th[data-k]:after{content:' ↕';color:#4a4343}.l2 th.asc:after{content:' ↑';color:#d0262d}.l2 th.desc:after{content:' ↓';color:#d0262d}"
             ".l2 label.chk{display:flex;gap:6px;align-items:center;font-size:14px;color:#b3aa9b}.l2 .more{margin:12px 0}")


def enhance_lists(lst_html, rows, tf):
    """Add a new filterable ledger to the Lists page (and keep the original one behind a button)."""
    data = [[r.get(c, "") for c in COLS] for r in rows]
    s = re.sub(r'<section class="l2".*?<!--/l2-->', "", lst_html, flags=re.S)
    if "/*lists2*/" not in s:
        s = s.replace("</style>", LISTS_CSS + "\n.ledger{display:none}.show-old .ledger{display:block}\n</style>", 1)
    block = ('<section class="l2" id="l2"><div class="controls">'
             '<input id="q" type="search" placeholder="Search player, detachment or event" aria-label="Search">'
             '<select id="fac" aria-label="Faction"><option value="">All factions</option></select>'
             '<select id="det" aria-label="Detachment"><option value="">All detachments</option></select>'
             '<select id="mis" aria-label="Mission"><option value="">All missions</option></select>'
             '<select id="wkn" aria-label="Weekend"><option value="recent">Last 4 weeks</option></select>'
             '<select id="rec" aria-label="Record"><option value="">Any record</option><option value="0">Undefeated</option><option value="1">One loss</option><option value="6">6+ wins</option></select>'
             '<select id="size" aria-label="Event size"><option value="0">Any size</option><option value="20">20+ players</option><option value="40">40+ players</option><option value="60">60+ players</option><option value="100">100+ players</option></select>'
             '<label class="chk"><input type="checkbox" id="team"> Team armies only</label>'
             '<button class="btn" id="reset" type="button">Reset</button><button class="btn" id="copy" type="button">Copy link</button>'
             '<span class="src" id="ct"></span></div>'
             '<div class="tbl"><table><thead><tr><th data-k="iso">Date</th><th data-k="player">Player</th><th data-k="faction">Faction</th>'
             '<th data-k="det">Detachment</th><th data-k="mission">Mission</th><th data-k="event">Event</th><th data-k="players" class="num">Players</th><th data-k="w" class="num">Record</th></tr></thead>'
             '<tbody id="lt"></tbody></table></div><div class="more"><button class="btn" id="more" type="button">Show more</button>'
             '<button class="btn" id="old" type="button">Show original table</button></div>'
             '<p class="src">Links keep your filters, so you can share a view in Discord. Team armies come from team.json and the Team page forms.</p></section>'
             '<script>(function(){const C=' + jd(COLS) + ',D=' + jd(data) + '.map(r=>Object.fromEntries(C.map((c,i)=>[c,r[i]]))),TF=' + jd(tf) + ';'
             'const $=id=>document.getElementById(id),esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",\'"\':"&quot;"}[c]));'
             'const d1=r=>(r.det||"").split(" · ")[0]||"Unknown";let lim=100,sk="iso",sd=-1;'
             'const uniq=a=>[...new Set(a.filter(Boolean))].sort();'
             'const fill=(el,vals,keep)=>{const v=keep??el.value;el.length=1;vals.forEach(x=>el.add(new Option(x,x)));el.value=vals.includes(v)?v:"";};'
             'fill($("fac"),uniq(D.map(r=>r.faction)));fill($("mis"),uniq(D.map(r=>r.mission)));'
             'const wks=[...new Map(D.filter(r=>r.wk&&r.wk!=="Earlier").sort((a,b)=>a.iso<b.iso?1:-1).map(r=>[r.wk,1])).keys()];wks.forEach(w=>$("wkn").add(new Option(w,w)));$("wkn").add(new Option("All lists","all"));'
             'if(!TF.length){$("team").disabled=true;$("team").parentNode.title="Add team armies in team.json";}'
             'function dets(){fill($("det"),uniq(D.filter(r=>!$("fac").value||r.faction===$("fac").value).map(d1)));}'
             'const F=["q","fac","det","mis","wkn","rec","size"];'
             'function state(){const p=new URLSearchParams();F.forEach(k=>{const v=$(k).value;if(v&&!(k==="wkn"&&v==="recent")&&!(k==="size"&&v==="0"))p.set(k,v);});'
             'if($("team").checked)p.set("team","1");if(sk!=="iso"||sd!==-1)p.set("sort",sk+(sd>0?"":"-"));return p;}'
             'function draw(){const q=$("q").value.toLowerCase(),f=$("fac").value,dt=$("det").value,m=$("mis").value,w=$("wkn").value,rc=$("rec").value,sz=+$("size").value,tm=$("team").checked;'
             'let r=D.filter(x=>(!f||x.faction===f)&&(!dt||d1(x)===dt)&&(!m||x.mission===m)&&(w==="all"||(w==="recent"?x.wk!=="Earlier":x.wk===w))'
             '&&(rc===""||(rc==="6"?x.w>=6:x.l==+rc))&&(+x.players||0)>=sz&&(!tm||TF.includes(x.faction))'
             '&&(!q||(x.player+" "+x.det+" "+x.event+" "+x.faction).toLowerCase().includes(q)));'
             'r.sort((a,b)=>{let A=a[sk],B=b[sk];if(sk==="w"){A=a.w*10-a.l;B=b.w*10-b.l;}if(sk==="players"){A=+A||0;B=+B||0;}return (A>B?1:A<B?-1:0)*sd;});'
             '$("ct").textContent=r.length+" lists";'
             '$("lt").innerHTML=r.slice(0,lim).map(x=>`<tr><td>${esc(x.date)}</td><td>${esc(x.player)}</td><td><a href="factions.html#${encodeURIComponent(x.faction)}">${esc(x.faction)}</a></td>'
             '<td>${esc(x.det)}</td><td>${esc(x.mission)}</td><td>${esc(x.event)}</td><td class="num">${esc(x.players)}</td><td class="num${x.l?"":" good"}">${esc(x.rec)}</td></tr>`).join("")'
             '||\'<tr><td colspan=8 class="empty">No lists match.</td></tr>\';'
             '$("more").hidden=r.length<=lim;document.querySelectorAll("#l2 th[data-k]").forEach(t=>t.className=(t.className.includes("num")?"num ":"")+(t.dataset.k===sk?(sd>0?"asc":"desc"):""));'
             'const p=state().toString();history.replaceState(null,"",p?"#"+p:location.pathname);}'
             'function load(){const h=location.hash.slice(1),p=new URLSearchParams(h.includes("=")?h:"");'
             'if(p.get("fac")||p.get("faction"))$("fac").value=p.get("fac")||p.get("faction");dets();'
             'F.forEach(k=>{if(k!=="fac"&&p.get(k)!==null)$(k).value=p.get(k);});$("team").checked=p.get("team")==="1";'
             'const s=p.get("sort");if(s){sd=s.endsWith("-")?-1:1;sk=s.replace(/-$/,"");}}'
             '$("fac").onchange=()=>{dets();lim=100;draw();};["q"].forEach(k=>$(k).oninput=()=>{lim=100;draw();});'
             '["det","mis","wkn","rec","size","team"].forEach(k=>$(k).onchange=()=>{lim=100;draw();});'
             'document.querySelectorAll("#l2 th[data-k]").forEach(t=>t.onclick=()=>{const k=t.dataset.k;sd=sk===k?-sd:(k==="iso"||k==="w"||k==="players"?-1:1);sk=k;draw();});'
             '$("more").onclick=()=>{lim+=200;draw();};$("reset").onclick=()=>{F.forEach(k=>$(k).value=k==="wkn"?"recent":k==="size"?"0":"");$("team").checked=false;sk="iso";sd=-1;dets();draw();};'
             '$("copy").onclick=()=>{navigator.clipboard&&navigator.clipboard.writeText(location.href);$("copy").textContent="Copied";setTimeout(()=>$("copy").textContent="Copy link",1500);};'
             '$("old").onclick=()=>{document.body.classList.toggle("show-old");$("old").textContent=document.body.classList.contains("show-old")?"Hide original table":"Show original table";};'
             'load();draw();})();</script><!--/l2-->')
    i = s.find('<section class="ledger"')
    return s[:i] + block + s[i:] if i >= 0 else s.replace("</body>", block + "</body>", 1)



KICK = re.compile(r'(<p class="kicker">Bound by War meta report · Warhammer 40,000 · 11th edition · )(?:<strong>Updated [^<]*</strong> · )?(?:covers )?([^<]*)</p>')


def fix_kicker(s, today):
    """Put the update date first on the Meta page and label the range as the period covered."""
    d = f"{today.day} {today.strftime('%b %Y')}"
    return KICK.sub(lambda m: f'{m.group(1)}<strong>Updated {d}</strong> · covers {m.group(2)}</p>', s, count=1)



# ----------------------------------------------------------------------------- news: pros page, meta summary, faction news
NEWS_CSS = (".glance{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px;margin-top:14px}"
            ".glance .card h3{margin-top:0}.glance ul,.news ul{margin:0;padding-left:18px}.glance li,.news li{margin:5px 0;color:#b3aa9b;font-size:14px}"
            ".glance li b,.news li b{color:#e6e0d3}.news li a.src2{color:#8a8176;font-size:12px}.arch summary{color:#8a8176}")


def _pt(p): return f'<li>{E(p["text"])} <a class="src2" href="{E(p["url"])}" target="_blank" rel="noopener">({E(p.get("source", "source"))})</a></li>'


def big_wins(rows, n=12):
    return sorted([r for r in recent(rows) if (r.get("w") or 0) >= 6 and not r.get("l")], key=lambda r: (-(r.get("w") or 0), -(r.get("players") or 0)))[:n]


def _when(s):
    try: return dt.date.fromisoformat(s).strftime("%d %b").lstrip("0")
    except Exception: return ""


def _pt(p): return (f'<li>{E(p["text"])} <a class="src2" href="{E(p["url"])}" target="_blank" rel="noopener">({E(p.get("source", "source"))}'
                    + (f', {_when(p["date"])}' if p.get("date") else "") + ")</a></li>")


def _brief(w, first):
    d = dt.date.fromisoformat(w["date"])
    h = (f'<section class="news"><p class="kicker">{"This week" if first else "Earlier"} · written {E(d.strftime("%a %d %b %Y"))}</p>'
         + (f'<h2>{E(w["headline"])}</h2>' if w.get("headline") and not first else "<h2>The week in brief</h2>"))
    if w.get("summary"): h += "<ul>" + "".join(_pt(p) for p in w["summary"]) + "</ul>"
    for t in w.get("themes", []):
        if t.get("points"): h += f'<h3>{E(t["title"])}</h3><ul>' + "".join(_pt(p) for p in t["points"]) + "</ul>"
    return h + "</section>"


def render_news_pros(X, news, state, today):
    rows = load_rows(); items = news.get("items", [])
    srcs = sorted({i["source"] for i in items})
    weeks = news.get("weeks") or [{"date": news["date"], "headline": news.get("headline", ""), "summary": news.get("summary", []), "themes": news.get("themes", [])}]
    lede = (f"Built from <strong>{len(items)} competitive articles</strong> from the last four weeks across {len(srcs)} sources ({E(', '.join(srcs))}). "
            "Newest first: each Wednesday's briefing goes to the top and older ones move down, dated, until they drop out after four weeks. Every point links to where it came from.") if items else "No relevant articles in the last four weeks."
    body = f"<style>{FEAT_CSS}{NEWS_CSS}</style>"
    for n, w in enumerate(weeks): body += _brief(w, n == 0)
    fac = news.get("factions", {})
    if fac:
        cards = "".join(f'<div class="card"><h3><a href="factions.html#{E(f)}" style="color:inherit">{E(f)}</a></h3><ul>' + "".join(_pt(p) for p in v[:3]) + "</ul></div>"
                        for f, v in sorted(fac.items(), key=lambda kv: -len(kv[1]))[:12])
        body += f'<section class="news"><h2>Factions in the news</h2><div class="grid">{cards}</div></section>'
    bw = big_wins(rows)
    if bw:
        body += ("<section><h2>6-0 and better, last four weeks</h2>" + table(["Date", "Player", "Faction", "Detachment", "Event", "Players", "Record"],
                 [[E(r.get("date", "")), E(r["player"]), f'<a href="factions.html#{E(r["faction"])}">{E(r["faction"])}</a>', E(r.get("det", "")), E(r.get("event", "")), r.get("players") or "", f'<span class="good">{E(r["rec"])}</span>']
                  for r in sorted(bw, key=lambda r: r.get("iso", ""), reverse=True)], nums=(5, 6))
                 + '<p class="src">From Listhammer\'s faction pages. <a href="lists.html#rec=6">All 6+ win lists</a>.</p></section>')
    if items:
        lis = "".join(f'<li><b>{E(_when(i["date"]))}</b> · {E(i["source"])}: <a href="{E(i["link"])}" target="_blank" rel="noopener">{E(i["title"])}</a> '
                      f'<span class="pill">{E(i.get("cat", ""))}</span></li>' for i in items)
        body += f'<section class="news"><h2>Every article we read, newest first</h2><ul>{lis}</ul></section>'
    h1 = E(weeks[0].get("headline") or "What the pros are saying")
    return X.page("pros.html", "What the pros say", h1, lede, body, state, today)


def glance_html(news, hist, rows, team, ent, events, state, today):
    R = recent(rows); al_pts = [h for h in hist if "al" in h]; al = al_pts[-1]["al"] if al_pts else {}
    cards = []
    if R:
        fc = Counter(r["faction"] for r in R).most_common(3); dc = Counter((r["faction"], det1(r)) for r in R).most_common(1)
        clean_ = sum(1 for r in R if not r.get("l")); evs = len({r.get("event") for r in R})
        li = [f"<b>{len(R)}</b> winning lists from <b>{evs}</b> events, {clean_} undefeated.",
              "Most winning lists: " + ", ".join(f"<b>{E(f)}</b> ({n})" for f, n in fc) + "."]
        if dc: li.append(f"Top build: <b>{E(dc[0][0][0])} {E(dc[0][0][1])}</b> ({dc[0][1]} lists).")
        if al:
            top = sorted(al, key=lambda f: -al[f][0])
            li.append(f"Best win rate: <b>{E(top[0])}</b> {pct(al[top[0]][0])}; worst: {E(top[-1])} {pct(al[top[-1]][0])}.")
        bw = big_wins(rows, 1)
        if bw: li.append(f"Biggest result: <b>{E(bw[0]['player'])}</b> {E(bw[0]['rec'])} with {E(bw[0]['faction'])} at {E(bw[0].get('event', ''))}.")
        cards.append(("The meta", li))
    m = movers(hist)
    if m and (m["up"] or m["down"]):
        li = [f"Rising: " + ", ".join(f"<b>{E(f)}</b> {pp(c)}" for f, c, _, _ in m["up"][:3]) + "." if m["up"] else "",
              f"Falling: " + ", ".join(f"<b>{E(f)}</b> {pp(c)}" for f, c, _, _ in m["down"][:3]) + "." if m["down"] else ""]
        cards.append(("Movers", [x for x in li if x] + ['<a href="history.html">Full history</a>']))
    if news and (news.get("summary") or news.get("headline")):
        li = ([f"<b>{E(news['headline'])}</b>"] if news.get("headline") else []) + [
              f'{E(p["text"])} <a class="src2" href="{E(p["url"])}" target="_blank" rel="noopener">({E(p.get("source", ""))})</a>' for p in news.get("summary", [])[:3]]
        cards.append(("In the news", li + ['<a href="pros.html">Read the full round-up</a>']))
    r = (state.get("rules") or {})
    if r.get("new"):
        cards.append(("Rules", [f"<b>New rules update v{E(r.get('version', ''))}</b>, published {E(r.get('date', ''))}.",
                                '<a href="https://40k-rules.warhammer-community.com/en/update-log" target="_blank" rel="noopener">Update log</a>']))
    members = team.get("members", [])
    if members:
        tf = sorted({f for mm in members for f in mm.get("factions", [])})
        li = []
        rated = sorted([f for f in tf if f in al], key=lambda f: -al[f][0])
        if rated:
            li.append(f"Strongest team army right now: <b>{E(rated[0])}</b> {pct(al[rated[0]][0])}.")
            if len(rated) > 1: li.append(f"Weakest: {E(rated[-1])} {pct(al[rated[-1]][0])}.")
        if m:
            mv = {f: c for f, c, _, _ in m["all"]}
            hot = sorted([f for f in tf if f in mv], key=lambda f: -mv[f])
            if hot and mv[hot[0]] > 0: li.append(f"Best mover among team armies: <b>{E(hot[0])}</b> {pp(mv[hot[0]])}.")
        go = defaultdict(set)
        for sg in ent.get("signup", []):
            for k in (_key(sg.get("event link")), _key(sg.get("event name"))):
                if k: go[k].add(sg.get("player", ""))
        nxt = next((e for e in sorted(events, key=lambda e: e.get("date", "")) if e.get("date", "") >= today.isoformat()
                    and (go.get(_key(e.get("link"))) or go.get(_key(e.get("name"))))), None)
        if nxt:
            who = sorted((go.get(_key(nxt.get("link")), set()) | go.get(_key(nxt.get("name")), set())) - {""})
            li.append(f'Next team event: <b>{E(nxt["name"])}</b>, {E(dt.date.fromisoformat(nxt["date"]).strftime("%a %d %b"))} ({E(", ".join(who))}). <a href="prep.html">Prep pack</a>')
        tw = sum(1 for g in ent.get("game", []) if g.get("result") == "Win"); tn = len(ent.get("game", []))
        if tn: li.append(f"Team practice: {tw} wins from {tn} games logged.")
        if li: cards.append(("For the team", li))
    if not cards: return ""
    html_ = "".join(f'<div class="card"><h3>{E(t)}</h3><ul>' + "".join(f"<li>{x}</li>" for x in li if x) + "</ul></div>" for t, li in cards)
    return f'<section id="glance"><h2>This week at a glance</h2><div class="glance">{html_}</div></section>'


def put_glance(s, block):
    if "/*glance*/" not in s: s = s.replace("</style>", "/*glance*/" + FEAT_CSS + NEWS_CSS + "\n</style>", 1)
    s = re.sub(r"<!--glance-->.*?<!--/glance-->", "", s, flags=re.S)
    if not block: return s
    blk = "<!--glance-->" + block + "<!--/glance-->"
    for anchor in ("<!--movers-->", '<section class="figs"'):
        i = s.find(anchor)
        if i >= 0: return s[:i] + blk + s[i:]
    return s.replace("</body>", blk + "</body>", 1)


def faction_news_html(f, news):
    pts = (news or {}).get("factions", {}).get(f, [])
    arts = [i for i in (news or {}).get("items", []) if f in (i.get("factions") or [])][:5]
    if not pts and not arts: return ""
    h = "<h3>In the news</h3>"
    if pts: h += '<ul class="news">' + "".join(_pt(p) for p in pts[:4]) + "</ul>"
    if arts: h += '<p class="src">Articles mentioning them: ' + "; ".join(f'<a href="{E(i["link"])}" target="_blank" rel="noopener">{E(i["title"])}</a> ({E(i["source"])})' for i in arts) + ".</p>"
    return h




def apply_meta_ai(s, news):
    """Swap the stats-template headline and intro for the AI's champion-style write-up."""
    if not news or news.get("mode") != "ai" or not news.get("meta_headline"): return s
    h = E(news["meta_headline"])
    for f in sorted(set(news.get("factions", {})) | {x for i in news.get("items", []) for x in i.get("factions", [])}, key=len, reverse=True):
        h = re.sub(rf"(?<![>\w]){re.escape(E(f))}(?![\w<])", f"<b>{E(f)}</b>", h)
    s = re.sub(r"<h1>.*?</h1>", lambda m: f"<h1>{h}</h1>", s, count=1, flags=re.S)
    if news.get("meta_lede"):
        upd = re.search(r"Updated \d{1,2} [A-Z][a-z]+ \d{4}\.", s)
        lede = E(news["meta_lede"]) + (" " + upd.group(0) if upd else "")
        s = re.sub(r'<p class="lede">.*?</p>', lambda m: f'<p class="lede">{lede}</p>', s, count=1, flags=re.S)
    return s

# ----------------------------------------------------------------------------- hook for extras.render_site
def extend_site(X, today, ent, state, team):
    hist = X.load("data/history.json", []); mdata = X.load("data/matchups.json", {})
    files = {"factions.html": render_factions(X, hist, mdata, team, ent, state, today),
             "prep.html": render_prep(X, hist, mdata, X.load("data/events.json", []), team, ent, state, today)}
    for fn, s in files.items(): open(fn, "w", encoding="utf-8").write(s)
    news = _load("data/news.json", {})
    if news.get("date"):
        try: open("pros.html", "w", encoding="utf-8").write(render_news_pros(X, news, state, today)); files["pros.html"] = 1
        except Exception as e: print("News pros page skipped:", str(e)[:200])
    m = movers(hist)
    for fn, before, link in (("history.html", "<section>", False), ("index.html", '<section class="figs"', True)):
        try:
            s = open(fn, encoding="utf-8").read()
            s = put_movers(s, movers_html(m, link), before)
            if fn == "index.html":
                s = fix_kicker(s, today)
                s = apply_meta_ai(s, news)
                s = put_glance(s, glance_html(news, hist, load_rows(), team, ent, X.load("data/events.json", []), state, today))
            open(fn, "w", encoding="utf-8").write(s)
        except FileNotFoundError: pass
    return list(files)
