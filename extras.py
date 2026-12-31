"""Bound by War site extras: team tracker, history, matchups, events, rules alerts,
pro feed, optional AI summary and Discord post. Used by build_site.py."""
import json, os, re, html, urllib.request, datetime as dt, email.utils
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

E = html.escape
SLUG_NAMES = {'adepta-sororitas': 'Adepta Sororitas', 'adeptus-custodes': 'Adeptus Custodes', 'adeptus-mechanicus': 'Adeptus Mechanicus',
    'aeldari': 'Aeldari', 'astra-militarum': 'Astra Militarum', 'black-templars': 'Black Templars', 'blood-angels': 'Blood Angels',
    'chaos-daemons': 'Chaos Daemons', 'chaos-knights': 'Chaos Knights', 'chaos-space-marines': 'Chaos Space Marines',
    'dark-angels': 'Dark Angels', 'death-guard': 'Death Guard', 'deathwatch': 'Deathwatch', 'drukhari': 'Drukhari',
    'emperors-children': "Emperor's Children", 'genestealer-cult': 'Genestealer Cults', 'grey-knights': 'Grey Knights',
    'imperial-agents': 'Imperial Agents', 'imperial-knights': 'Imperial Knights', 'leagues-of-votann': 'Leagues of Votann',
    'necrons': 'Necrons', 'orks': 'Orks', 'space-marines': 'Space Marines', 'space-wolves': 'Space Wolves',
    'tau-empire': "T'au Empire", 'thousand-sons': 'Thousand Sons', 'tyranids': 'Tyranids', 'world-eaters': 'World Eaters'}

def norm_fac(n):
    n = (n or "").strip()
    return "Genestealer Cults" if n == "Genestealer Cult" else n

def load(p, default):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return default

def save(p, obj):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False, indent=1)

def http(url, data=None, headers=None, timeout=30):
    h = {"User-Agent": "BoundByWarMetaBot/1.0 (weekly)"}; h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=timeout) as r: return r.read()

def pct(x): return f"{x:.1f}%" if isinstance(x, (int, float)) else "–"

# ---------------------------------------------------------------- team issues
GH_NAMES = {}
PREFIX = {"[Game]": "game", "[List]": "list", "[Result]": "result", "[Signup]": "signup"}

def fetch_issues(repo, token):
    out = []
    for page in range(1, 21):
        b = http(f"https://api.github.com/repos/{repo}/issues?state=all&per_page=100&page={page}",
                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
        items = json.loads(b)
        if not items: break
        out += items
    return out

def parse_form(body):
    f = {}
    for m in re.finditer(r"^### (.+?)\s*\n(.*?)(?=^### |\Z)", body or "", flags=re.S | re.M):
        v = m.group(2).strip()
        v = re.sub(r"^```[a-z]*\n|\n?```$", "", v).strip()
        f[m.group(1).strip().lower()] = "" if v == "_No response_" else v
    return f

def team_entries(issues, allow_anyone=False):
    ent = {"game": [], "list": [], "result": [], "signup": []}
    global GH_NAMES
    GH_NAMES = {(m.get("github") or "").lower(): (m.get("name") or m.get("tag")) for m in load("team.json", {}).get("members", []) if m.get("github")}
    for i in issues:
        if "pull_request" in i or i.get("state_reason") == "not_planned": continue
        if not allow_anyone and i.get("author_association") not in ("OWNER", "MEMBER", "COLLABORATOR"): continue
        kind = next((v for k, v in PREFIX.items() if i.get("title", "").startswith(k)), None)
        if not kind: continue
        f = parse_form(i.get("body", ""))
        login = ((i.get("user") or {}).get("login") or "").lower()
        if login in GH_NAMES: f["player"] = GH_NAMES[login]
        f["_url"] = i.get("html_url", ""); f["_n"] = i.get("number", 0); f["_created"] = (i.get("created_at") or "")[:10]
        ent[kind].append(f)
    return ent

def team_factions(team, ent):
    s = set(norm_fac(x) for x in team.get("factions", []))
    for m in team.get("members", []): s |= set(norm_fac(x) for x in m.get("factions", []))
    for g in ent.get("game", []): s.add(norm_fac(g.get("your army")))
    for l in ent.get("list", []): s.add(norm_fac(l.get("faction")))
    return sorted(x for x in s if x in SLUG_NAMES.values())

# ---------------------------------------------------------------- page shell
CSS = """:root{--bg:#0b0a0a;--panel:#161313;--rule:#2a2525;--rule2:#3e3636;--text:#e6e0d3;--text2:#b3aa9b;--muted:#8a8176;--red:#d0262d;--redbg:rgba(208,38,45,.16);
--head:'Barlow Condensed','Arial Narrow',Arial,sans-serif;--body:'IBM Plex Sans','Segoe UI',Arial,sans-serif;--mono:'IBM Plex Mono',Consolas,monospace}
*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--text);font-family:var(--body);line-height:1.5}
.wrap{max-width:1180px;margin:0 auto;padding:32px 24px 56px}.kicker{font-family:var(--mono);font-size:12px;color:var(--muted);margin:0 0 12px}
h1{font-family:var(--head);font-weight:700;font-size:clamp(32px,5.5vw,60px);line-height:1;margin:0;text-transform:uppercase;max-width:20ch}h1 b{color:var(--red)}
h2{font-family:var(--head);font-weight:500;font-size:24px;line-height:1.15;margin:0 0 8px;text-transform:uppercase}
h3{font-family:var(--head);font-weight:500;font-size:19px;margin:18px 0 6px;text-transform:uppercase;color:var(--red)}
.lede{color:var(--text2);max-width:64ch;margin:16px 0 0}.lede strong{color:var(--text)}
section{border-top:1px solid var(--rule2);margin-top:40px;padding-top:24px}
.tbl{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;font-family:var(--mono);font-size:12px;color:var(--muted);font-weight:500;border-bottom:1px solid var(--rule2);padding:8px 10px}
td{padding:9px 10px;border-bottom:1px solid var(--rule);vertical-align:top}td.num,th.num{text-align:right;font-family:var(--mono);font-variant-numeric:tabular-nums}
tr:hover td{background:rgba(208,38,45,.06)}.good{color:var(--red);font-weight:600}.bad{color:var(--muted)}
.btn{display:inline-block;font-size:14px;color:var(--text);background:var(--redbg);border:1px solid var(--red);border-radius:3px;padding:8px 12px;text-decoration:none;margin:4px 8px 4px 0}
.controls{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0;align-items:center}
input,select{font:inherit;font-size:14px;background:var(--panel);color:var(--text);border:1px solid var(--rule2);border-radius:3px;padding:8px 10px;min-width:0}
input:focus,select:focus,button:focus-visible{outline:2px solid var(--red);outline-offset:1px}
.seg{display:inline-flex;border:1px solid var(--rule2);border-radius:3px;overflow:hidden}.seg button{font:inherit;font-size:13px;background:transparent;color:var(--text2);border:0;padding:8px 12px;cursor:pointer}
.seg button+button{border-left:1px solid var(--rule2)}.seg button[aria-pressed=true]{background:var(--redbg);color:var(--red)}
.empty{color:var(--muted);padding:12px 0}.src{font-family:var(--mono);font-size:11px;color:var(--muted)}a{color:var(--text2)}
details{border-bottom:1px solid var(--rule);padding:10px 0}summary{cursor:pointer}pre{white-space:pre-wrap;font-family:var(--mono);font-size:12px;color:var(--text2)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}.grid>div{min-width:0}.card{border:1px solid var(--rule);padding:14px;border-radius:3px}
.card p{margin:4px 0;color:var(--text2);font-size:14px}.big{font-family:var(--mono);font-size:28px;color:var(--text)}
footer{margin-top:40px;font-size:12px;color:var(--muted)}
.pros-grid{display:grid;grid-template-columns:1fr 1fr;gap:28px 40px;margin-top:18px}.pros-grid>div{min-width:0}
.pros p,.pros li{color:var(--text2);font-size:14px;line-height:1.55;margin:0 0 8px}.pros ul{padding-left:18px;margin:0}.pros strong{color:var(--text)}
.pros blockquote{margin:6px 0 10px;padding-left:12px;border-left:2px solid var(--red);color:var(--text);font-size:14px}
.gap{color:var(--muted);font-size:13px}.note{color:var(--text2);font-size:14px;max-width:70ch}
@media(max-width:860px){.pros-grid{grid-template-columns:1fr}}"""
NAV_CSS = """/*site-nav*/.site-nav{position:sticky;top:0;z-index:10;display:flex;gap:2px;overflow-x:auto;background:rgba(11,10,10,.95);border-bottom:1px solid #3e3636;padding:0 12px}
.site-nav a{font-family:'Barlow Condensed','Arial Narrow',Arial,sans-serif;font-size:17px;text-transform:uppercase;color:#b3aa9b;text-decoration:none;padding:12px;border-bottom:2px solid transparent;white-space:nowrap}
.site-nav a[aria-current=page]{color:#e6e0d3;border-bottom-color:#d0262d}
.rules-alert{background:rgba(208,38,45,.16);border-bottom:1px solid #d0262d;color:#e6e0d3;padding:10px 24px;font-size:14px}.rules-alert a{color:#e6e0d3}"""
NAV = [("index.html", "Meta"), ("lists.html", "Lists"), ("factions.html", "Factions"), ("pros.html", "Pros"), ("matchups.html", "Matchups"), ("prep.html", "Prep"), ("mathhammer.html", "Mathhammer"), ("team.html", "Team"), ("events.html", "Events"), ("history.html", "History")]
FONTS = '<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;700&family=IBM+Plex+Sans:wght@400;600&family=IBM+Plex+Mono&display=swap" rel="stylesheet">'
HC = '<script src="https://cdn.jsdelivr.net/npm/highcharts@12.1.2/highcharts.js"></script>'

def nav(active):
    return '<nav class="site-nav" aria-label="Site">' + "".join(
        f'<a href="{h}"' + (' aria-current="page"' if h == active else '') + f'>{t}</a>' for h, t in NAV) + '</nav>'

def alert_html(state, today):
    """Rules banner removed at the team's request; new rules still show in the Meta page's at-a-glance box."""
    return ""

def page(fn, title, h1, lede, body, state, today, charts=False):
    return ('<!DOCTYPE html><html lang="en-GB"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{E(title)} · Bound by War</title>{FONTS}<style>{CSS}\n{NAV_CSS}</style>{HC if charts else ""}</head><body>'
            f'{nav(fn)}{alert_html(state, today)}<div class="wrap"><p class="kicker">Bound by War · Warhammer 40,000 · updated {today.day} {today.strftime("%B %Y")}</p>'
            f'<h1>{h1}</h1><p class="lede">{lede}</p>{body}'
            '<footer>Meta data from <a href="https://listhammer.info/">listhammer.info</a>. Team data comes from this site\'s GitHub forms.</footer></div></body></html>')

def inject_nav(path, active, state, today):
    s = open(path, encoding="utf-8").read()
    if "/*site-nav*/" not in s: s = s.replace("</style>", NAV_CSS + "\n</style>", 1)
    s = re.sub(r'<nav class="site-nav".*?</nav>', "", s, flags=re.S)
    s = re.sub(r'<div class="rules-alert">.*?</div>', "", s, flags=re.S)
    s = s.replace("<body>", "<body>\n" + nav(active) + alert_html(state, today), 1)
    open(path, "w", encoding="utf-8").write(s)

def inject_index(path, state, today):
    inject_nav(path, "index.html", state, today)
    if os.path.exists("lists.html") and path == "index.html": inject_nav("lists.html", "lists.html", state, today)

TEMPLATE = "data/meta_template.html"
LISTS_LINK = ('<section class="lists-link" id="lists-link"><h2>The full ledger</h2><p class="note">Every winning list, with search, faction, '
              'weekend and record filters, now has its own page. <a href="lists.html">Open the Lists tab</a>.</p></section>')

def split_lists(full):
    """From the full meta page, make the Meta page (ledger hidden) and the Lists page (ledger only)."""
    idx = full
    if 'id="lists-link"' not in idx:
        idx = idx.replace('<section class="ledger">', LISTS_LINK + '\n<section class="ledger">', 1)
    if "/*hide-ledger*/" not in idx:
        idx = idx.replace("</style>", "/*hide-ledger*/.ledger{display:none}.lists-link .note{color:#b3aa9b;font-size:14px}.lists-link a{color:#e6e0d3}\n</style>", 1)
    li = full.replace("/*hide-ledger*/.ledger{display:none}", "")
    li = re.sub(r"url\('data:image/[^']+'\)", "none", li)
    li = re.sub(r'<header class="hero"[^>]*>.*?</header>', "", li, flags=re.S)
    li = re.sub(r'<section class="(lists-link|pros)"[^>]*>.*?</section>', "", li, flags=re.S)
    li = li.replace("</style>", "/*lists-only*/.figs,.wr,.pros,.lists-link,.lede{display:none}.ledger{border-top:0;margin-top:24px;padding-top:0}\n</style>", 1)
    li = re.sub(r"<h1>.*?</h1>", "<h1>Every <b>winning list</b>, searchable</h1>", li, count=1, flags=re.S)
    li = re.sub(r"<title>.*?</title>", "<title>Lists · Bound by War</title>", li, count=1, flags=re.S)
    li = li.replace("<h2>The full ledger</h2>", '<p class="note" style="color:#b3aa9b;max-width:70ch">Every undefeated and one-loss list from Listhammer\'s faction pages. Search by player, detachment or event, filter by faction, weekend or record, and sort any column.</p>', 1)
    return idx, li

def chart_js(code):
    return ("<script>(function(){const C={red:'#d0262d',g1:'#6e6660',g2:'#4a4343',text:'#e6e0d3',text2:'#b3aa9b',muted:'#8a8176',rule:'#2a2525'};"
            "Highcharts.setOptions({chart:{backgroundColor:'transparent',style:{fontFamily:\"'IBM Plex Sans','Segoe UI',Arial,sans-serif\"}},title:{text:null},credits:{enabled:false},"
            "tooltip:{backgroundColor:'#1a1616',borderColor:'#3e3636',style:{color:C.text}},legend:{itemStyle:{color:C.text2,fontWeight:'400'},itemHoverStyle:{color:C.text},itemHiddenStyle:{color:'#4a4343'}},"
            "xAxis:{labels:{style:{color:C.text2}},lineColor:C.rule,tickLength:0},yAxis:{title:{text:null},gridLineColor:C.rule,labels:{style:{color:C.muted}}}});"
            + code + "})();</script>")

def jdump(x): return json.dumps(x, ensure_ascii=False).replace("</", "<\\/")

# ---------------------------------------------------------------- history
def update_history(hist, today, gt_wr, al_wr, rows_recent, wr_fresh=True):
    e = {"date": today.isoformat(), "lists": dict(Counter(r["faction"] for r in rows_recent))}
    if wr_fresh:
        e["gt"] = {norm_fac(w[0]): [w[1], w[3]] for w in gt_wr}
        e["al"] = {norm_fac(w[0]): [w[1], w[3]] for w in al_wr}
    wk = lambda s: dt.date.fromisoformat(s).isocalendar()[:2]
    hist = [h for h in hist if wk(h.get("date", "1970-01-01")) != wk(e["date"])] + [e]
    return sorted(hist, key=lambda h: h["date"])[-104:]

def render_history(hist, tf, state, today):
    pts = [h for h in hist if "al" in h]
    if not pts:
        body = '<p class="empty">No weekly data yet. The first Wednesday rebuild adds the first point.</p>'
        return page("history.html", "Meta history", "Meta history", "Faction win rates week by week.", body, state, today)
    last = pts[-1]["al"]
    facs = sorted(last, key=lambda f: -last[f][0])
    show = set(tf) or set(facs[:6])
    body = ('<section><div class="controls"><div class="seg" role="group" aria-label="Event size"><button data-v="al" aria-pressed="true">GTs + RTTs</button>'
            '<button data-v="gt" aria-pressed="false">GTs only</button></div><button class="btn" id="all" type="button">Show all factions</button>'
            '<button class="btn" id="none" type="button">Hide all</button></div><div id="hist" style="height:560px"></div>'
            '<p class="src">Each point is the Listhammer 4-week win rate read that Wednesday. Click a faction in the legend to show or hide it. '
            + ('Your team\'s armies are shown first.' if tf else 'Showing the current top six; add your armies in team.json to feature them.')
            + f' History starts {E(pts[0]["date"])}.</p></section>')
    code = ("const H=" + jdump(pts) + ",F=" + jdump(facs) + ",S=" + jdump(sorted(show)) + ";let ch;"
            "function draw(v){const pal=['#d0262d','#e6e0d3','#b3aa9b','#c9a54c','#8a8176','#7a9bb3','#a3302a','#6e6660'];let i=0;"
            "const ser=F.map(f=>{const vis=S.includes(f);return{name:f,visible:vis,color:vis?pal[(i++)%pal.length]:'#4a4343',"
            "data:H.filter(h=>h[v]&&h[v][f]).map(h=>({x:Date.parse(h.date),y:h[v][f][0],g:h[v][f][1]}))}});"
            "if(ch)ch.destroy();ch=Highcharts.chart('hist',{chart:{type:'line'},xAxis:{type:'datetime'},yAxis:{labels:{format:'{value}%'},"
            "plotLines:[{value:50,width:1,color:C.text2}]},plotOptions:{series:{marker:{enabled:true,radius:3},lineWidth:2}},"
            "tooltip:{pointFormat:'{series.name}: <b>{point.y}%</b> over {point.g} games'},legend:{enabled:true},series:ser});}"
            "draw('al');document.querySelectorAll('.seg button').forEach(b=>b.onclick=()=>{document.querySelectorAll('.seg button').forEach(x=>x.setAttribute('aria-pressed','false'));"
            "b.setAttribute('aria-pressed','true');draw(b.dataset.v);});"
            "document.getElementById('all').onclick=()=>ch.series.forEach(s=>s.setVisible(true,false))||ch.redraw();"
            "document.getElementById('none').onclick=()=>{ch.series.forEach(s=>s.setVisible(false,false));ch.redraw();};")
    lede = f"How each faction's win rate moves from week to week. <strong>{E(facs[0])}</strong> lead the latest reading at {pct(last[facs[0]][0])}."
    return page("history.html", "Meta history", "Who's rising, who's falling", lede, body + chart_js(code), state, today, charts=True)

# ---------------------------------------------------------------- matchups
def parse_matchups(cells):
    out = {}
    for c in cells or []:
        if len(c) < 6: continue
        try:
            wr = float(c[1].strip().rstrip("%")); games = int(re.sub(r"\D", "", c[5]) or 0)
        except ValueError: continue
        d = re.sub(r"[^\d\-+]", "", c[2]); out[norm_fac(c[0].split("\n")[0])] = {"wr": wr, "diff": int(d) if d not in ("", "-", "+") else None, "games": games}
    return out

def render_matchups(mdata, tf, state, today):
    by = mdata.get("by", {})
    if not by:
        return page("matchups.html", "Matchups", "Matchups", "Matchup tables appear after the first weekly rebuild.", "", state, today)
    facs = sorted(by)
    first = tf[0] if tf else facs[0]
    glance = ""
    for f in tf:
        m = {k: v for k, v in by.get(f, {}).items() if v["games"] >= 20}
        if not m: continue
        best = sorted(m, key=lambda k: -m[k]["wr"])[:3]; worst = sorted(m, key=lambda k: m[k]["wr"])[:3]
        glance += (f'<div class="card"><h3>{E(f)}</h3><p><strong>Best into:</strong> ' + ", ".join(f"{E(k)} {pct(m[k]['wr'])}" for k in best)
                   + '</p><p><strong>Worst into:</strong> ' + ", ".join(f"{E(k)} {pct(m[k]['wr'])}" for k in worst) + '</p></div>')
    opts = ""
    if tf: opts += '<optgroup label="Team armies">' + "".join(f'<option{" selected" if f == first else ""}>{E(f)}</option>' for f in tf) + '</optgroup>'
    opts += '<optgroup label="All factions">' + "".join(f'<option{" selected" if (f == first and not tf) else ""}>{E(f)}</option>' for f in facs) + '</optgroup>'
    body = ((f'<section><h2>Your armies at a glance</h2><div class="grid">{glance}</div><p class="src">Opponents with 20+ games only.</p></section>' if glance else "")
            + f'<section><h2>Pick an army</h2><div class="controls"><label for="pick" class="src">Army</label><select id="pick">{opts}</select></div>'
            '<div class="tbl"><table><thead><tr><th>Opponent</th><th class="num">Win rate</th><th class="num">Avg VP margin</th><th class="num">Games</th></tr></thead><tbody id="mt"></tbody></table></div>'
            f'<p class="src">Listhammer, {E(mdata.get("view", "last 4 weeks"))}, read {E(mdata.get("updated", ""))}. Red: 55%+ for your army. Grey: 45% or below. Fewer than 20 games is a thin sample.</p></section>')
    code = ("const B=" + jdump(by) + ";const esc=s=>String(s).replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
            "function show(f){const m=B[f]||{};const k=Object.keys(m).sort((a,b)=>m[b].wr-m[a].wr);document.getElementById('mt').innerHTML=k.length?k.map(o=>{const r=m[o];"
            "const cl=r.wr>=55?'good':(r.wr<=45?'bad':'');return `<tr><td>${esc(o)}</td><td class=\"num ${cl}\">${r.wr.toFixed(1)}%</td><td class=\"num\">${r.diff===null?'–':(r.diff>0?'+':'')+r.diff}</td><td class=\"num\">${r.games}</td></tr>`}).join('')"
            ":'<tr><td colspan=4 class=empty>No matchup data for this army yet.</td></tr>';}"
            "const p=document.getElementById('pick');p.onchange=()=>show(p.value);show(p.value);")
    lede = "How each army does into every other faction, from Listhammer's matchup tables" + (", with your team's armies first." if tf else ".")
    return page("matchups.html", "Matchups", "Know your matchups", lede, body + "<script>(function(){" + code + "})();</script>", state, today)

# ---------------------------------------------------------------- events
REGIONS = [{"code": "gb-eng", "name": "England"}, {"code": "gb-sct", "name": "Scotland"}, {"code": "gb-wls", "name": "Wales"},
           {"code": "gb-nir", "name": "Northern Ireland"}, {"code": "us", "name": "United States", "gt_only": True}]

def regions(team):
    out = []
    for r in team.get("event_regions") or REGIONS:
        if isinstance(r, str): r = next((x for x in REGIONS if x["code"] == r), {"code": r, "name": r})
        out.append(r)
    return out

def _d(day, mon, today):
    d = dt.datetime.strptime(f"{day} {mon} {today.year}", "%d %b %Y").date()
    return d.replace(year=today.year + 1) if d < today - dt.timedelta(days=60) else d

def parse_events(items, today, region="", gt_only=False):
    out = []
    for it in items or []:
        L = [x.strip() for x in it.get("text", "").split("\n") if x.strip()]
        if len(L) < 3: continue
        m = re.match(r"^[A-Z][a-z]{2} (\d{1,2}) ([A-Z][a-z]{2})(?: - [A-Z][a-z]{2} (\d{1,2}) ([A-Z][a-z]{2}))?$", L[0])
        if not m: continue
        d = _d(m.group(1), m.group(2), today)
        end = _d(m.group(3), m.group(4), today) if m.group(3) else d
        if end < d: end = end.replace(year=end.year + 1)
        venue, _, reg = L[2].partition(" · ")
        tags = [x for x in L[3:] if x in ("40k", "AoS", "RTT", "GT", "Singles", "Teams", "Doubles")]
        if gt_only and "GT" not in tags: continue
        status = next((x for x in L[3:] if re.search(r"spots? left|Full", x)), "")
        out.append({"date": d.isoformat(), "end": end.isoformat(), "name": L[1], "venue": venue, "reg": reg, "tags": tags,
                    "status": status, "link": it.get("href", ""), "region": region})
    return out

def _key(s): return re.sub(r"[^a-z0-9]", "", (s or "").lower())

def render_events(events, signups, state, today, regs=None):
    regs = regs or REGIONS
    ev = sorted([e for e in events if "40k" in e["tags"] and e.get("end", e["date"]) >= today.isoformat()], key=lambda e: e["date"])
    going = defaultdict(list)
    for s in signups:
        going[_key(s.get("event link"))].append(s.get("player", "")); going[_key(s.get("event name"))].append(s.get("player", ""))
    matched = set(); rows = []; per = Counter()
    for e in ev:
        reg = e.get("region") or regs[0]["code"]
        if per[reg] >= 300: continue
        per[reg] += 1
        who = sorted(set(going.get(_key(e["link"]), []) + going.get(_key(e["name"]), [])) - {""})
        if who: matched |= {_key(e["link"]), _key(e["name"])}
        d = dt.date.fromisoformat(e["date"]); end = dt.date.fromisoformat(e.get("end", e["date"]))
        ds = d.strftime("%a %d %b") + (" – " + end.strftime("%a %d %b") if end != d else "")
        kind = "GT" if "GT" in e["tags"] else "RTT"
        fmt = next((t for t in ("Teams", "Doubles") if t in e["tags"]), "Singles")
        rows.append({"d": ds, "name": e["name"], "venue": e["venue"], "reg": e["reg"], "kind": kind, "fmt": fmt, "status": e["status"],
                     "link": e["link"], "who": who, "r": reg})
    extra = [s for s in signups if _key(s.get("event link")) not in matched and _key(s.get("event name")) not in matched]
    ex_html = ""
    if extra:
        ex_html = ('<section><h2>Other team sign-ups</h2><div class="tbl"><table><thead><tr><th>Date</th><th>Event</th><th>Who</th></tr></thead><tbody>'
                   + "".join(f'<tr><td>{E(s.get("date", ""))}</td><td>' + (f'<a href="{E(s["event link"])}" target="_blank" rel="noopener">{E(s.get("event name", ""))}</a>' if s.get("event link", "").startswith("http") else E(s.get("event name", "")))
                             + f'</td><td>{E(s.get("player", ""))}</td></tr>' for s in sorted(extra, key=lambda s: s.get("date", "")))
                   + '</tbody></table></div></section>')
    uk = [r for r in regs if r["code"].startswith("gb-")]
    opts = ""
    if uk:
        opts += '<optgroup label="United Kingdom">' + "".join(f'<option value="{E(r["code"])}">{E(r["name"])} ({per[r["code"]]})</option>' for r in uk)
        if len(uk) > 1: opts += f'<option value="uk">All UK ({sum(per[r["code"]] for r in uk)})</option>'
        opts += '</optgroup>'
    for r in regs:
        if not r["code"].startswith("gb-"):
            opts += f'<option value="{E(r["code"])}">{E(r["name"])}{" GTs" if r.get("gt_only") else ""} ({per[r["code"]]})</option>'
    gtonly = [r["code"] for r in regs if r.get("gt_only")]
    teamct = sum(1 for r in rows if r["who"])
    body = ('<section><div class="controls"><label for="rg" class="src">Region</label><select id="rg">' + opts + '</select>'
            '<input id="q" type="search" placeholder="Search event, venue or city" aria-label="Search">'
            '<div class="seg" role="group" aria-label="Type" id="kseg"><button data-k="all" aria-pressed="true">All</button><button data-k="GT" aria-pressed="false">GTs</button>'
            '<button data-k="RTT" aria-pressed="false" id="rttb">RTTs</button><button data-k="team" aria-pressed="false">Team going</button></div><span class="src" id="ct"></span></div>'
            '<div class="tbl"><table><thead><tr><th>Date</th><th>Event</th><th>Venue</th><th>Type</th><th>Registered</th><th>Team going</th></tr></thead><tbody id="ev"></tbody></table></div>'
            '<p class="src">Upcoming 40k events from <a href="https://listhammer.info/community-events">Listhammer\'s event finder</a>, refreshed every Wednesday. '
            + ('The United States shows GTs only. ' if gtonly else '') +
            'Sign up on the organiser\'s page, then add yourself with the "I\'m going" form on the Team page.</p></section>' + ex_html)
    code = ("const R=" + jdump(rows) + ",G=" + jdump(gtonly) + ";const esc=s=>String(s).replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));let k='all';"
            "const rg=document.getElementById('rg');"
            "function inReg(e){const v=rg.value;return v==='uk'?e.r.startsWith('gb-'):e.r===v;}"
            "function draw(){const gt=G.includes(rg.value);document.getElementById('rttb').hidden=gt;if(gt&&k==='RTT'){k='all';document.querySelectorAll('#kseg button').forEach(x=>x.setAttribute('aria-pressed',x.dataset.k==='all'));}"
            "const q=document.getElementById('q').value.toLowerCase();const r=R.filter(e=>inReg(e)&&(k==='all'||(k==='team'?e.who.length:e.kind===k))&&(!q||(e.name+' '+e.venue).toLowerCase().includes(q)));"
            "document.getElementById('ct').textContent=r.length+' events';document.getElementById('ev').innerHTML=r.length?r.map(e=>`<tr><td>${e.d}</td><td><a href=\"${esc(e.link)}\" target=\"_blank\" rel=\"noopener\">${esc(e.name)}</a></td>"
            "<td>${esc(e.venue)}</td><td>${e.kind}${e.fmt!=='Singles'?' · '+e.fmt:''}</td><td>${esc(e.reg)}${e.status?' · '+esc(e.status):''}</td><td class=\"${e.who.length?'good':''}\">${esc(e.who.join(', '))}</td></tr>`).join('')"
            ":'<tr><td colspan=6 class=empty>No events match.</td></tr>';}"
            "rg.onchange=draw;document.getElementById('q').oninput=draw;document.querySelectorAll('#kseg button').forEach(b=>b.onclick=()=>{document.querySelectorAll('#kseg button').forEach(x=>x.setAttribute('aria-pressed','false'));b.setAttribute('aria-pressed','true');k=b.dataset.k;draw();});draw();")
    n_uk = sum(per[r["code"]] for r in uk); n_us = sum(per[c] for c in gtonly)
    lede = (f"<strong>{n_uk} upcoming 40k event{'' if n_uk == 1 else 's'} in the UK</strong>" + (f" and <strong>{n_us} US GT{'' if n_us == 1 else 's'}</strong>" if gtonly else "")
            + (f", with team members signed up for {teamct}." if teamct else ".")) if rows else "Events appear after the first weekly rebuild."
    return page("events.html", "Events", "Where we're fighting next", lede, body + "<script>(function(){" + code + "})();</script>", state, today)

# ---------------------------------------------------------------- team page
def _int(x):
    try: return int(re.sub(r"[^\d]", "", x))
    except Exception: return None

def render_team(ent, repo, state, today):
    G = sorted(ent["game"], key=lambda g: g.get("date") or g["_created"], reverse=True)
    new = lambda t: f"https://github.com/{repo}/issues/new?template={t}.yml" if repo else "#"
    buttons = (f'<p><a class="btn" href="{new("game")}">Log a game</a><a class="btn" href="{new("list")}">Add a list</a>'
               f'<a class="btn" href="{new("result")}">Add a result</a><a class="btn" href="{new("signup")}">I\'m going to an event</a></p>'
               '<p class="src">Free GitHub account needed. To remove an entry, close its issue as "not planned".</p>')
    # player summary, split by army
    P = defaultdict(lambda: {"w": 0, "l": 0, "d": 0, "armies": defaultdict(lambda: [0, 0, 0])})
    for g in G:
        p = P[g.get("player", "?")]; r = g.get("result", ""); k = 0 if r == "Win" else 1 if r == "Loss" else 2
        p["w" if k == 0 else "l" if k == 1 else "d"] += 1; p["armies"][g.get("your army", "") or "Unknown"][k] += 1
    cards = ""
    for name, p in sorted(P.items(), key=lambda kv: -(kv[1]["w"] + kv[1]["l"] + kv[1]["d"])):
        n = p["w"] + p["l"] + p["d"]; wr = 100 * (p["w"] + 0.5 * p["d"]) / n if n else 0
        arm = sorted(p["armies"].items(), key=lambda kv: -sum(kv[1]))
        rows = ""
        for a, (aw, al, ad) in arm:
            an = aw + al + ad; awr = 100 * (aw + 0.5 * ad) / an if an else 0
            cl = "good" if awr >= 55 else "bad" if awr <= 45 else ""
            rows += (f'<tr><td><a href="factions.html#{E(a)}">{E(a)}</a></td><td class="num">{aw}-{al}-{ad}</td>'
                     f'<td class="num {cl}">{awr:.0f}%</td></tr>')
        cards += (f'<div class="card"><h3>{E(name)}</h3><p class="big">{wr:.0f}%</p><p>{p["w"]}-{p["l"]}-{p["d"]} over {n} games'
                  + (f' with {len(arm)} armies' if len(arm) > 1 else '') + '</p>'
                  f'<table style="font-size:13px"><thead><tr><th>Army</th><th class="num">W-L-D</th><th class="num">Win %</th></tr></thead>'
                  f'<tbody>{rows}</tbody></table></div>')
    vs = defaultdict(lambda: [0, 0])
    for g in G:
        o = g.get("opponent army", ""); vs[o][1] += 1; vs[o][0] += 1 if g.get("result") == "Win" else 0.5 if g.get("result") == "Draw" else 0
    vs_rows = "".join(f'<tr><td>{E(o)}</td><td class="num">{v[1]}</td><td class="num {"good" if v[0] / v[1] >= .55 else "bad" if v[0] / v[1] <= .45 else ""}">{100 * v[0] / v[1]:.0f}%</td></tr>'
                      for o, v in sorted(vs.items(), key=lambda kv: -kv[1][1]))
    game_rows = "".join(
        f'<tr><td>{E(g.get("date") or g["_created"])}</td><td>{E(g.get("player", ""))}</td><td>{E(g.get("your army", ""))}</td><td>{E(g.get("opponent army", ""))}</td>'
        f'<td>{E(g.get("mission", ""))}</td><td class="{"good" if g.get("result") == "Win" else ""}">{E(g.get("result", ""))}</td>'
        f'<td class="num">{E(g.get("your score", ""))}{"–" + E(g.get("opponent score", "")) if g.get("opponent score") else ""}</td><td><a href="{E(g["_url"])}">#{g["_n"]}</a></td></tr>'
        for g in G[:200])
    games_html = (f'<section><h2>Practice games</h2><div class="grid">{cards}</div>'
                  + (f'<h3>Team record by opponent</h3><div class="tbl"><table><thead><tr><th>Opponent army</th><th class="num">Games</th><th class="num">Team win rate</th></tr></thead><tbody>{vs_rows}</tbody></table></div>'
                     f'<h3>All games</h3><div class="tbl"><table><thead><tr><th>Date</th><th>Player</th><th>Army</th><th>Opponent</th><th>Mission</th><th>Result</th><th class="num">Score</th><th></th></tr></thead><tbody>{game_rows}</tbody></table></div>'
                     if G else '<p class="empty">No games logged yet. Use "Log a game" above.</p>') + '</section>')
    Rs = sorted(ent["result"], key=lambda r: r.get("date") or r["_created"], reverse=True)
    res_html = ('<section><h2>Tournament results</h2>' + (
        '<div class="tbl"><table><thead><tr><th>Date</th><th>Player</th><th>Event</th><th class="num">Players</th><th>Army</th><th class="num">Record</th><th>Placing</th></tr></thead><tbody>'
        + "".join(f'<tr><td>{E(r.get("date", ""))}</td><td>{E(r.get("player", ""))}</td><td>' + (f'<a href="{E(r["results link"])}" target="_blank" rel="noopener">{E(r.get("event", ""))}</a>' if r.get("results link", "").startswith("http") else E(r.get("event", "")))
                  + f'</td><td class="num">{E(r.get("players", ""))}</td><td>{E(r.get("faction", ""))}</td><td class="num">{E(r.get("record", ""))}</td><td>{E(r.get("placing", ""))}</td></tr>' for r in Rs)
        + '</tbody></table></div>' if Rs else '<p class="empty">No results yet.</p>') + '</section>')
    Ls = sorted(ent["list"], key=lambda l: l["_created"], reverse=True)
    list_items = "".join(
        f'<details data-s="{E((l.get("player", "") + " " + l.get("faction", "") + " " + l.get("detachments", "") + " " + l.get("event", "")).lower())}"><summary><strong>{E(l.get("faction", ""))}</strong> · {E(l.get("detachments", ""))} · {E(l.get("player", ""))}'
        + (f' · {E(l["event"])}' if l.get("event") else "") + (f' · {E(l["record"])}' if l.get("record") else "") + f'</summary><pre>{E(l.get("army list", ""))}</pre></details>' for l in Ls)
    list_html = ('<section><h2>Army list library</h2>' + ('<div class="controls"><input id="lq" type="search" placeholder="Search player, army, detachment or event" aria-label="Search lists"></div>'
                 + list_items + '<script>document.getElementById("lq").oninput=e=>{const q=e.target.value.toLowerCase();document.querySelectorAll("details[data-s]").forEach(d=>d.style.display=d.dataset.s.includes(q)?"":"none")}</script>'
                 if Ls else '<p class="empty">No lists yet.</p>') + '</section>')
    n = len(G)
    pl = lambda k, w: f"{k} {w}" + ("" if k == 1 else "s")
    lede = (f"<strong>{pl(n, 'practice game')}</strong>, {pl(len(Rs), 'tournament result')} and {pl(len(Ls), 'army list')} from the team." if (n or Rs or Ls)
            else "Log practice games, tournament results and army lists here. Everything you add shows up on this page within a couple of minutes.")
    return page("team.html", "Team", "Bound by War, game by game", lede, buttons + games_html + res_html + list_html, state, today)

# ---------------------------------------------------------------- rules check
RULES_URL = "https://40k-rules.warhammer-community.com/en/update-log"
def check_rules(text, state, today):
    ms = re.findall(r"v(\d+(?:\.\d+)+)\s*[-–]\s*([A-Z][a-z]+ \d{1,2}, \d{4})", text or "")
    if not ms: return None
    ver, date = max(ms, key=lambda m: tuple(int(x) for x in m[0].split(".")))
    prev = (state.get("rules") or {}).get("version")
    pv = tuple(int(x) for x in prev.split(".")) if prev else None
    new = bool(prev) and tuple(int(x) for x in ver.split(".")) > pv
    if prev != ver and (pv is None or tuple(int(x) for x in ver.split(".")) > pv):
        state["rules"] = {"version": ver, "date": date, "detected": today.isoformat(), "new": new}
    return state["rules"] if new else None

# ---------------------------------------------------------------- pro feed
FEEDS = [("Art of War", "itunes:1592144900", None), ("Vanguard Tactics podcast", "itunes:1447379449", None),
         ("Vanguard Tactics blog", "https://www.vanguardtactics.com/blog?format=rss", None),
         ("Glasshammer", "https://www.glasshammergaming.co.uk/feed/", None), ("UKTC", "https://www.uktc.events/blog-feed.xml", None),
         ("Spikey Bits", "https://spikeybits.com/feed/", r"40k|meta|army list|tier|dataslate|balance|faq|errata")]

def _strip(t): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(t or ""))).strip()

def read_feed(spec):
    url = spec
    if spec.startswith("itunes:"):
        url = json.loads(http("https://itunes.apple.com/lookup?id=" + spec[7:]))["results"][0]["feedUrl"]
    root = ET.fromstring(http(url))
    out = []
    for it in list(root.iter("item")) + list(root.iter("{http://www.w3.org/2005/Atom}entry")):
        g = lambda tag: (it.findtext(tag) or it.findtext("{http://www.w3.org/2005/Atom}" + tag) or "")
        link = g("link")
        if not link:
            le = it.find("{http://www.w3.org/2005/Atom}link"); link = le.get("href") if le is not None else ""
        try: d = email.utils.parsedate_to_datetime(g("pubDate")).date()
        except Exception:
            try: d = dt.date.fromisoformat((g("published") or g("updated"))[:10])
            except Exception: continue
        desc = g("description") or g("summary") or it.findtext("{http://search.yahoo.com/mrss/}group/{http://search.yahoo.com/mrss/}description") or ""
        out.append({"title": _strip(g("title")), "link": link.strip(), "date": d.isoformat(), "desc": _strip(desc)[:1500]})
    return out

def collect_pro_items(today, days=21):
    items, notes = [], []
    for name, spec, rx in FEEDS:
        try:
            got = [i for i in read_feed(spec) if i["date"] >= (today - dt.timedelta(days=days)).isoformat()]
            if rx: got = [i for i in got if re.search(rx, i["title"], re.I)]
            for i in sorted(got, key=lambda i: i["date"], reverse=True)[:4]: i["source"] = name; items.append(i)
            if not got: notes.append(name)
        except Exception as e:
            notes.append(name)
    return items, notes

def ai_summary(items):
    key = os.environ.get("GEMINI_API_KEY")
    if not key: print("AI summary: no GEMINI_API_KEY secret found, skipping."); return ""
    if not items: print("AI summary: no pro items this week, skipping."); return ""
    model = os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash"
    lines = "\n".join(f'{n}. [{i["source"]}, {i["date"]}] {i["title"]} - {i["desc"][:350]} URL: {i["link"]}' for n, i in enumerate(items, 1))
    prompt = ("You summarise competitive Warhammer 40,000 content for a team website. Use ONLY the items below; do not add facts from memory. "
              "Write 3 to 6 bullet points in British English about what the pros are saying about the current meta, rules changes and winning lists. "
              "Start each bullet with '- ' and end it with the exact URL of the item it is based on, in square brackets. If the items say nothing useful, reply NONE.\n\n" + lines)
    try:
        b = http(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode(),
                 headers={"Content-Type": "application/json", "x-goog-api-key": key}, timeout=60)
        text = "".join(p.get("text", "") for p in json.loads(b)["candidates"][0]["content"]["parts"])
    except Exception as e:
        print("AI summary skipped:", str(e)[:200]); return ""
    ok = {i["link"].rstrip("/"): i["source"] for i in items}
    raw = [ln for ln in text.splitlines() if re.match(r"^\s*(?:[-*\u2022]|\d+[.)])\s+", ln)]
    lis = []
    for ln in raw:
        urls = [u.rstrip(".,;/") for u in re.findall(r"https?://[^\s\]\)>\"']+", ln)]
        url = next((u for u in urls if u in ok), None)
        if not url: continue
        body = re.sub(r"\[[^\]]*\]\(https?://[^)]+\)", "", ln)
        body = re.sub(r"[\[\(]?https?://[^\s\]\)]+[\]\)]?", "", body)
        body = re.sub(r"^\s*(?:[-*\u2022]|\d+[.)])\s+", "", body).replace("**", "").replace("()", "").strip(" -:;,.")
        if body: lis.append(f'<li>{E(body)}. (<a href="{E(url)}" target="_blank" rel="noopener">{E(ok[url])}</a>)</li>')
    print(f"AI summary: model {model}, {len(raw)} bullets returned, {len(lis)} kept." + ("" if lis else f" Reply started: {text[:200]!r}"))
    return ('<p><strong>This week, summarised by AI from the links below:</strong></p><ul>' + "".join(lis) + '</ul>') if lis else ""

def pro_feed_html(items, notes, today, summary=""):
    lis = "".join(f'<li><strong>{E(i["source"])}</strong>, {dt.date.fromisoformat(i["date"]).strftime("%d %b")}: '
                  f'<a href="{E(i["link"])}" target="_blank" rel="noopener">{E(i["title"])}</a></li>' for i in sorted(items, key=lambda i: i["date"], reverse=True))
    quiet = ""
    return (f'<div class="pro-feed" id="pro-feed"><h3 style="margin-top:28px">Latest from the pros (updated {today.day} {today.strftime("%b %Y")})</h3>'
            + summary + (f'<ul>{lis}</ul>' if lis else '') + quiet + '</div>')

def insert_pro_feed(index_html, block):
    if 'id="pro-feed"' in index_html:
        return re.sub(r'<div class="pro-feed" id="pro-feed">.*?</div>(?=\s*<h3 style="margin-top:28px">6-0)', lambda m: block, index_html, count=1, flags=re.S)
    return index_html.replace('<h3 style="margin-top:28px">6-0 and better', block + '\n  <h3 style="margin-top:28px">6-0 and better', 1)

# ---------------------------------------------------------------- pros page
PROS_FILE = "data/pros_section.html"
PROS_LINK = ('<section class="pros" id="pros-link"><h2>What the pros say</h2><p class="note">Pro commentary, rules changes and '
             '6-0 winners now have their own page. <a href="pros.html">Open the Pros tab</a>.</p></section>')

def load_text(p):
    try:
        with open(p, encoding="utf-8") as f: return f.read()
    except Exception: return ""

def save_text(p, t):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: f.write(t)

def extract_pros(index_html):
    m = re.search(r'<section class="pros">.*?</section>', index_html, flags=re.S)
    return m.group(0) if m else ""

def apply_pros(index_html, block=None):
    """Move the pros section out of the meta page into data/pros_section.html and refresh its feed."""
    sec = extract_pros(index_html)
    if sec:
        index_html = index_html.replace(sec, PROS_LINK, 1)
    else:
        sec = load_text(PROS_FILE)
    if sec:
        if block: sec = insert_pro_feed(sec, block)
        sec = re.sub(r"Commentary and rules changes gathered on [^.]*\.", "Commentary first written 26 December 2026; the \"Latest from the pros\" list refreshes every Wednesday.", sec)
        save_text(PROS_FILE, sec)
    return index_html

def render_pros(state, today):
    sec = load_text(PROS_FILE)
    if not sec:
        return page("pros.html", "What the pros say", "What the pros say", "Pro commentary appears after the first weekly rebuild.", "", state, today)
    m = re.search(r"<h2>(.*?)</h2>", sec, flags=re.S)
    h1 = "What the pros say"
    if m:
        t = re.sub(r"^What the pros say:\s*", "", m.group(1)).strip()
        if t: h1 = t[0].upper() + t[1:]
        sec = sec.replace(m.group(0), "", 1)
    lede = "What top players, coaches and analysts are saying about the current meta, plus rules updates and 6-0+ winners."
    return page("pros.html", "What the pros say", h1, lede, sec, state, today)

# ---------------------------------------------------------------- discord
def post_discord(msg):
    url = os.environ.get("DISCORD_WEBHOOK")
    if not url: return False
    try:
        http(url, data=json.dumps({"content": msg[:1990], "username": "Bound by War meta"}).encode(), headers={"Content-Type": "application/json"})
        return True
    except Exception as e:
        print("Discord post failed:", str(e)[:120]); return False

def discord_message(stats, rows_latest, rules, site):
    top = ", ".join(f"{f} {n}" for f, n in stats["top"][:3])
    wr = ", ".join(f"{w[0]} {w[1]}%" for w in stats["top_wr"][:3])
    big = [r for r in rows_latest if r["l"] == 0 and r["w"] >= 6]
    msg = [f"**Bound by War meta, updated {dt.date.today().strftime('%d %b')}**",
           f"Most winning lists (last 3 weekends): {top}", f"Top win rates (GTs + RTTs, 4 weeks): {wr}",
           f"Most played winning build: {stats['build'][0][0]} {stats['build'][0][1]} ({stats['build'][1]} lists)"]
    if big: msg.append("New 6-0+ lists: " + "; ".join(f"{r['player']} ({r['faction']}, {r['event']}, {r['rec']})" for r in big[:5]))
    if rules: msg.append(f":rotating_light: New rules update v{rules['version']} ({rules['date']}): {RULES_URL}")
    if site: msg.append(site)
    return "\n".join(msg)

# ---------------------------------------------------------------- render everything
def render_site(today, ent, repo):
    team = load("team.json", {}); state = load("data/state.json", {})
    tf = team_factions(team, ent)
    import mathhammer
    files = {"pros.html": render_pros(state, today),
             "mathhammer.html": mathhammer.render_mathhammer(page, state, today),
             "history.html": render_history(load("data/history.json", []), tf, state, today),
             "matchups.html": render_matchups(load("data/matchups.json", {}), tf, state, today),
             "events.html": render_events(load("data/events.json", []), ent["signup"], state, today, regions(team)),
             "team.html": render_team(ent, repo, state, today)}
    for fn, s in files.items(): open(fn, "w", encoding="utf-8").write(s)
    inject_index("index.html", state, today)
    import sys, features
    try: extra = features.extend_site(sys.modules[__name__], today, ent, state, team)
    except Exception as e: print("New feature pages skipped:", str(e)[:200]); extra = []
    return list(files) + extra
