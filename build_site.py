
import re, json, datetime as dt
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
AF="."
SLUGS=['adepta-sororitas','adeptus-custodes','adeptus-mechanicus','aeldari','astra-militarum','black-templars','blood-angels','chaos-daemons','chaos-knights','chaos-space-marines','dark-angels','death-guard','deathwatch','drukhari','emperors-children','genestealer-cult','grey-knights','imperial-agents','imperial-knights','leagues-of-votann','necrons','orks','space-marines','space-wolves','tau-empire','thousand-sons','tyranids','world-eaters']
MIS=["Take and Hold","Purge the Foe","Priority Assets","Reconnaissance","Disruption","Supply Drop","Burden of Trust","Linchpin","Terraform","Scorched Earth","Hidden Supplies","Unexploded Ordnance"]
FAC=["Adepta Sororitas","Adeptus Custodes","Adeptus Mechanicus","Aeldari","Astra Militarum","Black Templars","Blood Angels","Chaos Daemons","Chaos Knights","Chaos Space Marines","Dark Angels","Death Guard","Deathwatch","Drukhari","Emperor's Children","Genestealer Cults","Genestealer Cult","Grey Knights","Imperial Agents","Imperial Knights","Leagues of Votann","Necrons","Orks","Space Wolves","T'au Empire","Thousand Sons","Tyranids","World Eaters","Space Marines"]

def parse(c, today):
    out=[]; L=[x.strip() for x in c.split("\n")]
    for i,l in enumerate(L):
        m=re.match(r"^(.*)\((\d+) players\)$",l)
        if not m or i<2 or i+2>=len(L): continue
        ev=m.group(1).strip(); n=int(m.group(2)); name=L[i-2]; blob=L[i-1]; date=L[i+1]; rec=L[i+2]
        if not blob.startswith(name) or not re.match(r"^\d+ - \d+( - \d+)?$",rec): continue
        b=blob[len(name):].strip()
        if b.endswith(date): b=b[:-len(date)].strip()
        if b.endswith(ev): b=b[:-len(ev)]
        mis=next((x for x in MIS if b.endswith(x)),"")
        if mis: b=b[:-len(mis)]
        fac=next((f for f in sorted(FAC,key=len,reverse=True) if b.startswith(f)),"?")
        det=b[len(fac):] if fac!="?" else b
        if fac=="Genestealer Cult": fac="Genestealer Cults"
        parts=[p for p in re.split(r"(?<=[a-z'\)])(?=[A-Z])",det) if p]
        rec=rec.replace(" ",""); p=list(map(int,rec.split("-")))
        d=dt.datetime.strptime(f"{date} {today.year}","%b %d %Y").date()
        if d>today+dt.timedelta(days=7): d=d.replace(year=today.year-1)
        out.append(dict(player=name,faction=fac,det=" · ".join(parts),mission=mis,event=ev,players=n,date=date,iso=d.isoformat(),rec=rec,w=p[0],l=p[1],d=p[2] if len(p)>2 else 0))
    return out

def fetch_lists(url_fetch, today=None):
    today=today or dt.date.today()
    def g(s):
        try: r=url_fetch(url=f"https://listhammer.info/factions/{s}"); return s,(r.get("content","") if isinstance(r,dict) else "")
        except Exception as e: return s,""
    with ThreadPoolExecutor(8) as p: pages=list(p.map(g,SLUGS))
    rows=[]; seen=set(); counts={}
    for s,c in pages:
        pr=parse(c,today); counts[s]=len(pr)
        for r in pr:
            k=(r["player"],r["event"],r["faction"])
            if k not in seen and r["faction"]!="?": seen.add(k); rows.append(r)
    return rows, counts

def weekend_label(sun):
    thu=sun-dt.timedelta(days=3); fri=sun-dt.timedelta(days=2)
    a=fri; return (f"{a.day}–{sun.day} {sun.strftime('%b')}" if a.month==sun.month else f"{a.day} {a.strftime('%b')}–{sun.day} {sun.strftime('%b')}")

def wr_table(js):
    t=js["tables"]
    wr=[[re.sub(r"Genestealer Cult(?!s)","Genestealer Cults",x[0]),float(x[1].rstrip('%')),int(x[2]),int(x[3]),int(x[4]),int(x[5]),int(x[6])] for x in t[0]["rows"] if not x[0].startswith("All Space")]
    mi=[[x[1],float(x[2].rstrip('%')),int(x[3]),x[4]] for x in t[1]["rows"]]
    return wr,mi

def build(rows, gt_js, all_js, today=None, template=None):
    today=today or dt.date.today()
    s=open(template or f"{AF}/bound_by_war/template.html",encoding="utf-8").read()
    # weekends: Sunday on/after each date
    for r in rows:
        d=dt.date.fromisoformat(r["iso"]); r["sun"]=(d+dt.timedelta(days=(6-d.weekday())%7)).isoformat()
    start=today-dt.timedelta(days=28)
    inwin=lambda r: start.isoformat()<=r["iso"]<=today.isoformat()
    suns=sorted({r["sun"] for r in rows if inwin(r)},reverse=True)
    labels={x:weekend_label(dt.date.fromisoformat(x)) for x in suns}
    for r in rows: r["wk"]=labels.get(r["sun"],"Earlier") if inwin(r) else "Earlier"
    order=[labels[x] for x in sorted(suns)]          # oldest..newest
    W=[r for r in rows if r["wk"]!="Earlier"]
    fc=Counter(r["faction"] for r in W).most_common()
    dc=Counter((r["faction"],r["det"].split(" · ")[0]) for r in W).most_common(1)
    clean=sum(r["l"]==0 for r in W); evs=len({r["event"] for r in W})
    first=start; last=today
    rng=f"{first.day} {first.strftime('%B')}–{last.day} {last.strftime('%B %Y')}" if first.month!=last.month else f"{first.day}–{last.day} {last.strftime('%B %Y')}"
    data=[[r["player"],r["faction"],r["det"],r["mission"],r["event"],r["players"],r["date"],r["iso"],r["wk"],r["rec"],r["w"],r["l"],r["d"]] for r in rows]
    s=re.sub(r"const RAW=\[.*?\];\n","const RAW="+json.dumps(data,ensure_ascii=False).replace("</","<\\/")+";\n",s,count=1,flags=re.S)
    # weekend keys in JS
    pal=["C.rule","'#4a4343'","C.g2","C.g1","C.red"]
    cols=pal[-len(order):] if len(order)<=len(pal) else ["C.g2"]*(len(order)-1)+["C.red"]
    chart=("const WEEKS="+json.dumps(order,ensure_ascii=False)+",WCOL=["+",".join(cols)+"];const fc={};"
           "RECENT.forEach(d=>{fc[d.faction]=fc[d.faction]||{t:0};fc[d.faction][d.wk]=(fc[d.faction][d.wk]||0)+1;fc[d.faction].t++;});\n"
           "const fac=Object.entries(fc).sort((a,b)=>b[1].t-a[1].t||a[0].localeCompare(b[0]));\n"
           "Highcharts.chart('factions',{chart:{type:'bar'},xAxis:{categories:fac.map(f=>f[0])},\n"
           " tooltip:{shared:true},legend:{enabled:true,reversed:true,align:'left',verticalAlign:'top'},\n"
           " plotOptions:{bar:{stacking:'normal',borderWidth:0,pointPadding:.06,groupPadding:.04},series:{dataLabels:{enabled:false}}},\n"
           " series:WEEKS.map((w,i)=>Object.assign({name:w,color:WCOL[i],legendIndex:i,data:fac.map(f=>f[1][w]||0)},i===WEEKS.length-1?{dataLabels:{enabled:true,inside:false,"
           "formatter:function(){return this.point.stackTotal;},style:{color:C.text,textOutline:'none',fontFamily:\"'IBM Plex Mono',monospace\",fontWeight:'500'}}}:{}))});\n")
    s=re.sub(r"const (?:WEEKS=.*?;const )?fc=\{\};.*?(?=const dc=\{\};)",lambda m: chart,s,count=1,flags=re.S)
    sel=re.search(r'<select id="wk".*?</select>',s,flags=re.S).group(0)
    newsel='<select id="wk" aria-label="Weekend">\n      <option value="recent">Last 4 weeks</option>'+"".join(f'<option value="{l}">{l}</option>' for l in reversed(order))+'\n      <option value="all">All older lists too</option></select>'
    s=s.replace(sel,newsel)
    gt,gtm=wr_table(gt_js); al,alm=wr_table(all_js)
    s=re.sub(r"const VIEWS=\{.*?\};\n","const VIEWS="+json.dumps({"al":{"wr":al,"mi":alm,"label":"GTs + RTTs"},"gt":{"wr":gt,"mi":gtm,"label":"GTs only"}},ensure_ascii=False)+";\n",s,count=1,flags=re.S)
    # text
    t1,t2=fc[0],fc[1]; topal=sorted(al,key=lambda x:-x[1]); low=[x for x in sorted(al,key=lambda x:x[1]) if x[3]>=500][0]
    s=re.sub(r'<p class="kicker">.*?</p>',f'<p class="kicker">Bound by War meta report · Warhammer 40,000 · 11th edition · {rng}</p>',s,count=1,flags=re.S)
    s=re.sub(r"<h1>.*?</h1>",f"<h1><b>{t1[0]} and {t2[0]}</b> lead the last four weeks of winning lists</h1>",s,count=1,flags=re.S)
    rest=", ".join(f"{f} ({n})" for f,n in fc[2:4])
    s=re.sub(r'<p class="lede">.*?</p>',f'<p class="lede">Across the weekends of {", ".join(order[:-1])} and {order[-1]}, Listhammer recorded <strong>{len(W)} winning lists</strong> (undefeated or one loss) from <strong>{evs} events</strong>. {t1[0]} put up {t1[1]} of them and {t2[0]} {t2[1]}, with {rest} next. The single most common build was <strong>{dc[0][0][0]} {dc[0][0][1]}</strong>, with {dc[0][1]} lists. {clean} of the {len(W)} went undefeated. Updated {today.day} {today.strftime("%B %Y")}.</p>',s,count=1,flags=re.S)
    s=re.sub(r"(<section class=\"figs\">\s*<div>\s*<h2>).*?(</h2>)",rf"\g<1>{t1[0]} and {t2[0]} put up the most winning lists\g<2>",s,count=1,flags=re.S)
    s=re.sub(r"(<div id=\"dets\"></div>\s*<p class=\"src\">).*?(Source)",r"\g<1>Top 12 faction and detachment pairs, last four weeks. Detachment = first tag on each list. \g<2>",s,count=1,flags=re.S)
    s=re.sub(r"(<div>\s*<h2>)[^<]*(</h2>\s*<div id=\"dets\")",rf"\g<1>{dc[0][0][1]} is the most played winning build\g<2>",s,count=1,flags=re.S)
    s=re.sub(r"Red = [0-9–]+ [A-Za-z]{3}\.",f"Red = {order[-1]}.",s)
    s=re.sub(r"(<section class=\"wr\">\s*<h2>).*?(</h2>)",rf"\g<1>{topal[0][0]} top the win rates; {low[0]} sit at {low[1]:g}%\g<2>",s,count=1,flags=re.S)
    s=re.sub(r"read 2\d? [A-Z][a-z]{2} 20\d\d|read \d{1,2} [A-Z][a-z]{2} \d{4}",f"read {today.day} {today.strftime('%b %Y')}",s)
    s=re.sub(r"Snapshot of Listhammer's faction pages, read on [^.]*\.",f"Snapshot of Listhammer's faction pages, read on {today.day} {today.strftime('%B %Y')}.",s)
    s=re.sub(r'covers? \d[^,]*?(?=, the period where every faction is complete)',f"cover {rng}",s)
    stats=dict(lists=len(W),events=evs,clean=clean,top=fc[:4],build=dc[0],weekends=order,top_wr=topal[:3],low_wr=low)
    return s, stats


def current_pros(html):
    """Return the existing 'What the pros say' section (to use as the structure/style reference)."""
    m=re.search(r'<section class="pros">.*?</section>',html,flags=re.S); return m.group(0) if m else ""

def replace_pros(html, new_section):
    """Swap in a rebuilt pros section. new_section must start with <section class="pros"> and end with </section>."""
    assert new_section.strip().startswith('<section class="pros">') and new_section.strip().endswith('</section>')
    return re.sub(r'<section class="pros">.*?</section>',lambda m:new_section.strip(),html,count=1,flags=re.S)


# ---------------- GitHub runner (Playwright) ----------------
import sys, os
import extras as X

LIST_JS = """()=>{const t=[...document.querySelectorAll('table')].find(t=>{const h=(t.querySelector('thead')||t).innerText;return /Name/.test(h)&&/Result/.test(h)});
 if(!t) return []; return [...t.querySelectorAll('tbody tr')].map(r=>[...r.cells].map(c=>c.innerText.trim()))}"""
MATCH_JS = """()=>{const t=[...document.querySelectorAll('table')].find(t=>/Avg Diff/.test((t.querySelector('thead')||t).innerText));
 if(!t) return []; return [...t.querySelectorAll('tbody tr')].map(r=>[...r.cells].map(c=>c.innerText.trim()))}"""
STATS_JS = """()=>({tables:[...document.querySelectorAll('table')].slice(0,2).map(t=>({rows:[...t.querySelectorAll('tbody tr')].map(r=>[...r.cells].map(c=>c.innerText.trim().replace(/\\s+/g,' ')))}))})"""
EVENTS_JS = """()=>[...document.querySelectorAll('li')].filter(li=>[...li.querySelectorAll('a')].some(a=>/^Sign up/.test(a.innerText.trim()))).map(li=>({text:li.innerText,href:([...li.querySelectorAll('a')].find(a=>/^Sign up/.test(a.innerText.trim()))||{}).href||''}))"""

def cells_to_rows(cells, today):
    out=[]
    for c in cells:
        if len(c)<6: continue
        name=c[1]; fl=[x.strip() for x in c[2].split("\n") if x.strip()]; el=[x.strip() for x in c[3].split("\n") if x.strip()]
        date=c[4].strip(); rec=c[5].replace(" ","")
        if not fl or not el or "RTT" in el or not re.match(r"^\d+-\d+(-\d+)?$",rec): continue
        m=re.match(r"^\((\d+) players\)$",el[-1]); n=int(m.group(1)) if m else 0
        ev=el[0]; fac=X.norm_fac(fl[0])
        tags=fl[1:]; mis=tags[-1] if tags and tags[-1] in MIS else ""
        if mis: tags=tags[:-1]
        p=list(map(int,rec.split("-")))
        try: d=dt.datetime.strptime(f"{date} {today.year}","%b %d %Y").date()
        except ValueError: continue
        if d>today+dt.timedelta(days=7): d=d.replace(year=today.year-1)
        out.append(dict(player=name,faction=fac,det=" · ".join(tags),mission=mis,event=ev,players=n,date=date,iso=d.isoformat(),rec=rec,w=p[0],l=p[1],d=p[2] if len(p)>2 else 0))
    return out

def click_text(page, text):
    page.get_by_role("button", name=text, exact=True).first.click(); page.wait_for_timeout(2500)

def set_range(page):
    try:
        cb=page.get_by_role("combobox").first
        if "Last 4 Weeks" not in cb.inner_text():
            cb.click(); page.get_by_role("option",name="Last 4 Weeks").click(); page.wait_for_timeout(2500)
    except Exception as e:
        print("date range not set:", str(e)[:80])

def old_views(html):
    m=re.search(r"const VIEWS=(\{.*?\});\n",html,flags=re.S); v=json.loads(m.group(1))
    def back(wr,mi): return {"tables":[{"rows":[[w[0],f"{w[1]}%",*map(str,w[2:7]),""] for w in wr]},{"rows":[["",x[0],f"{x[1]}%",str(x[2]),x[3]] for x in mi]}]}
    return back(v["gt"]["wr"],v["gt"]["mi"]), back(v["al"]["wr"],v["al"]["mi"])

def get_entries():
    repo=os.environ.get("REPO",""); tok=os.environ.get("GITHUB_TOKEN","")
    team=X.load("team.json",{})
    if not (repo and tok): return {"game":[],"list":[],"result":[],"signup":[]}, repo
    try: return X.team_entries(X.fetch_issues(repo,tok), team.get("allow_anyone",False)), repo
    except Exception as e:
        print("Could not read team issues:", str(e)[:120]); return {"game":[],"list":[],"result":[],"signup":[]}, repo

def full(today):
    from playwright.sync_api import sync_playwright
    tpl=X.TEMPLATE if os.path.exists(X.TEMPLATE) else "index.html"; html_old=open(tpl,encoding="utf-8").read()
    team=X.load("team.json",{}); state=X.load("data/state.json",{})
    rows=[]; seen=set(); counts={}; notes=[]; matchups={}; events=[]; rules=None; wr_fresh=True
    with sync_playwright() as pw:
        b=pw.chromium.launch(); page=b.new_page(user_agent="Mozilla/5.0 BoundByWarMetaBot (weekly, 1 visit per page)")
        for s in SLUGS:
            try:
                page.goto(f"https://listhammer.info/factions/{s}",wait_until="networkidle",timeout=60000)
                set_range(page)
                try: click_text(page,"GTs")
                except Exception: pass
                r=cells_to_rows(page.evaluate(LIST_JS),today)
                try:
                    click_text(page,"GTs + RTTs"); m=X.parse_matchups(page.evaluate(MATCH_JS))
                    if m: matchups[X.SLUG_NAMES.get(s,s)]=m
                except Exception as e: notes.append(f"{s} matchups: {str(e)[:60]}")
            except Exception as e:
                r=[]; notes.append(f"{s}: {str(e)[:60]}")
            counts[s]=len(r)
            for x in r:
                k=(x["player"],x["event"],x["faction"])
                if k not in seen: seen.add(k); rows.append(x)
            page.wait_for_timeout(1500)
        try:
            page.goto("https://listhammer.info/stats",wait_until="networkidle",timeout=60000); set_range(page)
            click_text(page,"GTs"); gt_js=page.evaluate(STATS_JS)
            click_text(page,"GTs + RTTs"); all_js=page.evaluate(STATS_JS)
            if not gt_js["tables"] or len(gt_js["tables"][0]["rows"])<10: raise ValueError("stats table empty")
        except Exception as e:
            notes.append(f"win rates not refreshed: {str(e)[:60]}"); gt_js,all_js=old_views(html_old); wr_fresh=False
        try:
            page.goto(X.RULES_URL,wait_until="networkidle",timeout=60000); rules=X.check_rules(page.inner_text("body"),state,today)
        except Exception as e: notes.append(f"rules check: {str(e)[:60]}")
        for reg in X.regions(team):
            try:
                url=f"https://listhammer.info/community-events/{reg['code']}"+("?tier=gt" if reg.get("gt_only") else "")
                page.goto(url,wait_until="networkidle",timeout=60000)
                last=-1
                for _ in range(25):
                    n=page.evaluate("()=>document.querySelectorAll('li').length")
                    if n==last: break
                    last=n; page.mouse.wheel(0,30000); page.wait_for_timeout(900)
                got=X.parse_events(page.evaluate(EVENTS_JS),today,reg["code"],reg.get("gt_only",False))
                print(f"events {reg['code']}: {len(got)}"); events+=got
            except Exception as e: notes.append(f"events {reg['code']}: {str(e)[:60]}")
        b.close()
    print("lists per faction:",counts); print("notes:",notes)
    if len(rows)<200:
        print("Too few lists fetched; keeping the existing page."); sys.exit(1)
    html,stats=build(rows,gt_js,all_js,today=today,template=tpl)
    # pro feed (no AI needed) + optional AI summary
    items,quiet=X.collect_pro_items(today)
    html=X.apply_pros(html, X.pro_feed_html(items,quiet,today,""))
    X.save_text(X.TEMPLATE,html)
    idx,lst=X.split_lists(html)
    import features as F
    ent,repo=get_entries()
    try:
        F.save_rows(rows); lst=F.enhance_lists(lst,rows,X.team_factions(X.load("team.json",{}),ent))
    except Exception as e: print("Lists filters skipped:",str(e)[:200])
    open("index.html","w",encoding="utf-8").write(idx); open("lists.html","w",encoding="utf-8").write(lst)
    gt_wr,_=wr_table(gt_js); al_wr,_=wr_table(all_js)
    recent=[r for r in rows if r.get("wk","Earlier")!="Earlier"]
    X.save("data/history.json",X.update_history(X.load("data/history.json",[]),today,gt_wr,al_wr,recent,wr_fresh))
    try:
        import news as NW; NW.build(X,today,rows,stats)
    except Exception as e: print("News skipped:",str(e)[:200])
    if matchups: X.save("data/matchups.json",{"updated":today.isoformat(),"view":"GTs + RTTs, last 4 weeks","by":matchups})
    if events: X.save("data/events.json",events)
    X.save("data/state.json",state)
    X.render_site(today,ent,repo)
    latest=[r for r in rows if r.get("wk")==stats["weekends"][-1]]
    site=os.environ.get("SITE_URL") or (f"https://{repo.split('/')[0].lower()}.github.io/{repo.split('/')[1]}/" if "/" in repo else "")
    try: mv=F.discord_line(F.movers(X.load("data/history.json",[])))
    except Exception: mv=""
    hl=X.load("data/news.json",{}).get("headline")
    if hl: mv+="\n📰 "+hl+(f" {site}pros.html" if site else "")
    X.post_discord(X.discord_message(stats,latest,rules,"")+mv+("\n"+site if site else ""))
    print(stats)

def team_only(today):
    ent,repo=get_entries(); print("rendered:",X.render_site(today,ent,repo))

if __name__=="__main__":
    today=dt.date.today()
    (team_only if "--team" in sys.argv else full)(today)
