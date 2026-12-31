"""Bound by War weekly news: reads the full articles from a wide set of 40k sources, keeps the
competitive-relevant ones, and turns what they say into the Pros page, the Meta page summary and
per-faction news. Uses Google AI (GEMINI_API_KEY) when set; otherwise writes an extractive summary
from the articles' own sentences. Output: data/news.json."""
import json, os, re, html, datetime as dt
from collections import Counter, defaultdict
import datetime as dt

NEWS_FILE = "data/news.json"
FACTIONS = []
AI_STATUS = {"status": "not run"}
DAYS = 28
MAX_ARTICLES = 16

# name, feed, optional title filter (for general sites that cover more than 40k)
FEEDS = [("Art of War", "itunes:1592144900", None),
         ("Vanguard Tactics podcast", "itunes:1447379449", None),
         ("Vanguard Tactics blog", "https://www.vanguardtactics.com/blog?format=rss", None),
         ("Goonhammer", "https://www.goonhammer.com/feed/", r"40k|40,000|meta|competitive|hammer of math|start competing|codex|dataslate|balance|tournament|list"),
         ("Wargamer", "https://www.wargamer.com/warhammer-40k/feed", None),
         ("Spikey Bits", "https://spikeybits.com/feed/", r"40k|meta|army list|tier|datasheet|balance|faq|errata|points|rtt|gt\b|tournament|codex"),
         ("Frontline Gaming", "https://www.frontlinegaming.org/feed/", r"40k|40,000|meta|itc|tournament|list|codex|tier"),
         ("Bell of Lost Souls", "https://www.belloflostsouls.net/feed", r"40k|40,000|warhammer 40"),
         ("UKTC", "https://www.uktc.events/blog-feed.xml", None),
         ("Glasshammer", "https://www.glasshammergaming.co.uk/feed/", None)]

OTHER_GAMES = re.compile(r"kill team|age of sigmar|\baos\b|old world|horus heresy|necromunda|blood bowl|warcry|d&d|dungeons|star wars|marvel|bolt action|"
                         r"magic: the gathering|\bmtg\b|pok[eé]mon|lego|video game|space marine 2|boltgun|rogue trader|darktide|board game|deal|sale|% off|giveaway", re.I)
HOBBY = re.compile(r"^warhammer 40k: [^:]+ [–-] |deathless|enemies of all life|who are the|legend of|origins?|history of|weekend away|get your (five|team)|what.s coming to|got time for a game|belongs on a national circuit|ticket|venue|travel|hotel|registration opens|paint|hobby|lore|gladiatorial|brides of|\bmum\b|\bmom\b|family|from the archives|unbox|new models?|model(s)? revealed|preorder|pre-order|"
                   r"kit|miniatures? review|book|novel|black library|terrain build|cosplay|poster|battle mats?|merch|ai question|christmas card|story|interview with (?!.*(champion|winner))", re.I)
COMP = re.compile(r"\bmeta\b|tournament|\bgt\b|\brtt\b|undefeated|\d-0\b|winning list|army list|tier list|win rate|balance|dataslate|points|"
                  r"munitorum|\bmfm\b|faq|errata|codex|detachment|nerf|buff|competitive|top table|champion|worlds|matchup|stratagem|mission|tactic", re.I)

ALIASES = {"Adeptus Custodes": ["custodes"], "Adeptus Mechanicus": ["mechanicus", "admech", "ad mech"], "Adepta Sororitas": ["sororitas", "sisters of battle"],
           "Astra Militarum": ["astra militarum", "imperial guard"], "T'au Empire": ["t'au", "tau empire", "\\btau\\b"], "Genestealer Cults": ["genestealer", "\\bgsc\\b"],
           "Aeldari": ["aeldari", "\\beldar\\b", "craftworld"], "Leagues of Votann": ["votann"], "Space Marines": ["space marines", "ultramarines", "iron hands", "raven guard",
           "salamanders", "imperial fists", "white scars", "gladius"], "Chaos Space Marines": ["chaos space marines", "\\bcsm\\b"], "Chaos Daemons": ["daemons"],
           "Chaos Knights": ["chaos knights"], "Imperial Knights": ["imperial knights"], "Emperor's Children": ["emperor's children", "emperors children"]}


def _rx(f):
    base = [] if f == "Space Marines" else [re.escape(f.lower())]
    al = [a if ("\\" in a or "(" in a) else re.escape(a) for a in ALIASES.get(f, [])]
    if f == "Space Marines": al = ["(?<!chaos )space marines"] + al[1:]
    return re.compile("|".join(base + al), re.I)



SRC_NAMES = r"(?:Spikey Bits|Frontline Gaming|Wargamer|Goonhammer|Art of War|Vanguard Tactics|UKTC|Glasshammer|Bell of Lost Souls|Listhammer|BoLS)"


ABBR = {r"\bGCS\b": "GSC", r"\bG\.S\.C\.?": "GSC"}


def fix_abbr(t):
    for a, b in ABBR.items(): t = re.sub(a, b, t or "")
    return t


def strip_sources(t):
    t = re.sub(r"https?://\S+", "", t or "")
    t = re.sub(rf",?\s*(?:as|according to|per|via|reported by|noted by|highlighted by|as noted (?:in|by)|as highlighted (?:in|by)|as reported (?:in|by))\s+(?:the\s+)?{SRC_NAMES}(?:\s*(?:,|and)\s*{SRC_NAMES})*", "", t, flags=re.I)
    t = re.sub(rf"\s*\((?:{SRC_NAMES})(?:[^)]*)\)", "", t, flags=re.I)
    return re.sub(r"\s+([.,;])", r"\1", re.sub(r"\s{2,}", " ", t)).strip()


def faction_rx(names): return {f: _rx(f) for f in names}


def clean(t): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(t or ""))).strip()


def article_text(X, url, limit=6000):
    """Main paragraphs of an article page."""
    try: raw = X.http(url, timeout=25).decode("utf-8", "ignore")
    except Exception: return ""
    raw = re.sub(r"(?is)<(script|style|nav|header|footer|aside|form|figure)[^>]*>.*?</\1>", " ", raw)
    m = re.search(r"(?is)<article[^>]*>(.*?)</article>", raw) or re.search(r'(?is)class="[^"]*(entry-content|post-content|article-body|blog-item-content)[^"]*"[^>]*>(.*)', raw)
    body = m.group(m.lastindex) if m else raw
    ps = [clean(p) for p in re.findall(r"(?is)<(?:p|li|h2|h3)[^>]*>(.*?)</(?:p|li|h2|h3)>", body)]
    ps = [p for p in ps if len(p) > 50 and not re.search(r"cookie|subscribe|newsletter|sign up|affiliate|patreon\.com|all rights reserved", p, re.I)]
    return " ".join(ps)[:limit]


def sentences(t): return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"'“])", t) if 50 <= len(s.strip()) <= 320]


def category(title, text):
    s = (title + " " + text[:1500]).lower()
    if re.search(r"balance|dataslate|munitorum|\bmfm\b|faq|errata|points (changes|update)|nerf|buff|rules update|update log", s): return "Rules and balance"
    if re.search(r"\b\d-0\b|undefeated|winning lists|winner|won the|champion|\bgt\b|\brtt\b|tournament results|top table|podium", s): return "Results and winning lists"
    if re.search(r"tactic|guide|how to|tips|strategy|review|hammer of math|start competing|podcast|episode|analysis|tier", s): return "Analysis and tactics"
    return "News"


def collect(X, today, facnames):
    items, quiet = [], []
    cutoff = (today - dt.timedelta(days=DAYS)).isoformat()
    for name, spec, rx in FEEDS:
        try:
            got = [i for i in X.read_feed(spec) if i["date"] >= cutoff and i["date"] <= today.isoformat()]
            if rx: got = [i for i in got if re.search(rx, i["title"] + " " + i["desc"][:300], re.I)]
            got = [i for i in got if not OTHER_GAMES.search(i["title"]) and not HOBBY.search(i["title"])]
            for i in got: i["source"] = name
            items += sorted(got, key=lambda i: i["date"], reverse=True)[:6]
            if not got: quiet.append(name)
            if spec.startswith("https://www.youtube.com"): print(f"news feed {name}: {len(got)} relevant videos")
        except Exception as e:
            print(f"news feed {name} skipped: {str(e)[:80]}"); quiet.append(name)
    frx = faction_rx(facnames)
    for i in items:
        blob = i["title"] + " " + i["desc"]
        i["score"] = 3 * len(COMP.findall(blob)) + 2 * sum(1 for r in frx.values() if r.search(blob)) + (1 if i["date"] >= (today - dt.timedelta(days=7)).isoformat() else 0)
    items = [i for i in items if i["score"] >= 3]
    items.sort(key=lambda i: (-i["score"], i["date"]))
    seen, out = set(), []
    for i in items:
        k = re.sub(r"\W", "", i["title"].lower())[:50]
        if k in seen: continue
        seen.add(k); out.append(i)
    return out, quiet


def enrich(X, items, facnames):
    frx = faction_rx(facnames)
    for n, i in enumerate(items):
        i["text"] = article_text(X, i["link"]) if n < MAX_ARTICLES and not i["link"].endswith((".mp3", ".m4a")) and "youtube.com" not in i["link"] and "youtu.be" not in i["link"] else ""
        full = i["title"] + ". " + (i["text"] or i["desc"])
        i["factions"] = [f for f, r in frx.items() if r.search(full)]
        i["cat"] = category(i["title"], i["text"] or i["desc"])
        sc = []
        for s in sentences(i["text"] or i["desc"]):
            v = 2 * sum(1 for r in frx.values() if r.search(s)) + len(COMP.findall(s)) + (1 if re.search(r"\d+%|\d+-\d+|\+\d+|\d+ (points|pts)", s) else 0)
            if v >= 2: sc.append((v, s))
        i["points"] = [s for _, s in sorted(sc, key=lambda x: -x[0])[:3]]
    return items


# ----------------------------------------------------------------------------- AI write-up
def ai_writeup(X, items, stats_text):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        AI_STATUS["status"] = "no GEMINI_API_KEY secret found"; print("News AI:", AI_STATUS["status"]); return None
    src = "\n\n".join(f"ITEM {n}\nSOURCE: {i['source']} ({i['date']})\nTITLE: {i['title']}\nURL: {i['link']}\nTEXT: {(i['text'] or i['desc'])[:1800]}"
                      for n, i in enumerate(items[:14], 1))
    prompt = ("You are a multiple-time Warhammer 40,000 GT champion and meta analyst writing the weekly briefing for your UK tournament team. "
              "Write like a top player talking to teammates who want to win their next event: confident, analytical, specific. "
              "Explain WHAT is happening in the meta and WHY (rules changes, detachments, matchups, missions), and what it means for list building. "
              "Do NOT copy sentences or headlines from the articles; synthesise them in your own words. "
              "Completely ignore hobby, painting, lore, model releases, merchandise, personal stories and anything that is not competitive 40k. "
              "Use ONLY the stats and articles below; never invent numbers, results, players or rules. British English. "
              "The STATS are the source of truth for win rates, winning-list counts, builds and results: whenever an article quotes a different figure "
              "(articles are often older or cover a different period), use the STATS figure and do not repeat the article's. Never call a faction weak, stumbling or falling "
              "unless the STATS show it below 50% or falling since last week. Use full faction names; the only allowed abbreviations are GSC, CSM, AdMech and DG. "
              "Every news point must cite the URL of the article it comes from, exactly as given. Return JSON only, in this shape:\n"
              '{"meta_headline": "max 12 words, the single biggest meta story right now, from the current STATS only; no source names", '
              '"meta_lede": "3-4 sentences of champion-level analysis of the CURRENT meta (the last 4 weeks of STATS only) for the top of the meta page: who is winning and why, what is rising or falling, the build to beat and what to bring against it. Never mention websites, podcasts, authors or sources by name, and never use season-long or year-in-review figures here. No URLs.", '
              '"headline": "one punchy sentence on the biggest competitive story in the articles", '
              '"summary": [{"text": "...", "url": "..."}] (3-5 points, each an insight a competitive player can act on), '
              '"themes": [{"title": "Rules and balance | Results and winning lists | Analysis and tactics", "points": [{"text": "...", "url": "..."}]}], '
              '"factions": {"Exact faction name from this list: ' + ", ".join(FACTIONS) + '": [{"text": "...", "url": "..."}]}}\n\n'
              f"STATS (Listhammer, current):\n{stats_text}\n\nARTICLES:\n{src}")
    models = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-latest"] if m]
    data, tried, last = None, [], ""
    while models and data is None:
        model = models.pop(0)
        if model in tried: continue
        tried.append(model)
        try:
            b = X.http(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                       data=json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3}}).encode(),
                       headers={"Content-Type": "application/json", "x-goog-api-key": key}, timeout=90)
            text = "".join(p.get("text", "") for p in json.loads(b)["candidates"][0]["content"]["parts"])
            text = re.sub(r"^```(?:json)?|```$", "", text.strip()).strip()
            data = json.loads(text)
        except Exception as e:
            msg = str(e)
            try: msg += " | " + e.read().decode("utf-8", "ignore")[:400]
            except Exception: pass
            last = msg
            sug = re.findall(r"models/([a-z0-9.\-]+)", msg)
            for s in sug:
                if s not in tried and s != model: models.insert(0, s)
            print(f"News AI: model {model} failed, trying the next one.")
    if data is None:
        AI_STATUS["status"] = "error (tried " + ", ".join(tried) + "): " + re.sub(r"AIza[0-9A-Za-z_\-]+", "[key]", last)[:400]
        print("News AI skipped:", AI_STATUS["status"]); return None
    ok = {i["link"].rstrip("/"): i for i in items}
    def keep(pts):
        out = []
        for p in pts or []:
            if not isinstance(p, dict): continue
            u = (p.get("url") or "").rstrip("/").rstrip(".")
            if u in ok and p.get("text"): out.append({"text": fix_abbr(clean(p["text"]).replace("**", "")), "url": ok[u]["link"], "source": ok[u]["source"]})
        return out
    def canon(name):
        if name in FACTIONS: return name
        for f in FACTIONS:
            if _rx(f).search(name or ""): return f
        return None
    facs = {}
    for f, v in (data.get("factions") or {}).items():
        c = canon(f)
        if c: facs.setdefault(c, []).extend(v or [])
    data["factions"] = facs
    res = {"meta_headline": fix_abbr(strip_sources(clean(data.get("meta_headline", "")))), "meta_lede": fix_abbr(strip_sources(clean(data.get("meta_lede", "")))),
           "headline": clean(data.get("headline", "")), "summary": keep(data.get("summary")),
           "themes": [{"title": clean(t.get("title", "")), "points": keep(t.get("points"))} for t in data.get("themes", []) if isinstance(t, dict)],
           "factions": {f: keep(v) for f, v in (data.get("factions") or {}).items()}}
    res["themes"] = [t for t in res["themes"] if t["points"]]
    res["factions"] = {f: v for f, v in res["factions"].items() if v}
    n = len(res["summary"]) + sum(len(t["points"]) for t in res["themes"])
    AI_STATUS["status"] = f"ok: model {model}, {n} sourced points kept"; print("News AI:", AI_STATUS["status"])
    return res if res["summary"] or res["themes"] else None


# ----------------------------------------------------------------------------- no-key write-up
def extractive(items, top_faction=""):
    pts = lambda i, k=1: [{"text": s, "url": i["link"], "source": i["source"]} for s in i["points"][:k]]
    by_cat = defaultdict(list)
    for i in items:
        if i["points"]: by_cat[i["cat"]].append(i)
    summary = []
    for i in items[:8]:
        if i["points"] and len(summary) < 5 and i["source"] not in [p["source"] for p in summary[-1:]]: summary += pts(i)
    themes = [{"title": c, "points": [p for i in v[:4] for p in pts(i, 2)]} for c, v in sorted(by_cat.items())]
    facs = defaultdict(list)
    for i in items:
        for f in i["factions"]:
            s = next((s for s in i["points"] if _rx(f).search(s)), None)
            if s and len(facs[f]) < 4: facs[f].append({"text": s, "url": i["link"], "source": i["source"]})
    mentions = Counter(f for i in items for f in i["factions"])
    hl = ""
    if items:
        t = items[0]
        hl = f"{t['source']}: {t['title']}"
        if mentions: hl = f"{mentions.most_common(1)[0][0]} lead the conversation this week. " + hl
    return {"headline": hl, "summary": summary, "themes": themes, "factions": dict(facs)}


# ----------------------------------------------------------------------------- entry point
def stats_brief(X, stats, rows):
    hist = X.load("data/history.json", [])
    out = []
    if stats:
        out.append(f"Winning lists (undefeated or one loss), last 4 weeks: {stats.get('lists')} from {stats.get('events')} events, {stats.get('clean')} undefeated.")
        out.append("Most winning lists by faction: " + ", ".join(f"{f} {n}" for f, n in stats.get("top", [])) + ".")
        out.append(f"Most common winning build: {stats['build'][0][0]} {stats['build'][0][1]} ({stats['build'][1]} lists).")
    pts = [h for h in hist if "al" in h]
    if pts:
        al = pts[-1]["al"]; srt = sorted(al, key=lambda f: -al[f][0])
        out.append("Win rates, GTs + RTTs, last 4 weeks (faction win% games): " + "; ".join(f"{f} {al[f][0]}% {al[f][1]}" for f in srt) + ".")
    if len(pts) >= 2:
        a, b = pts[-2]["al"], pts[-1]["al"]
        ch = sorted([(f, round(b[f][0] - a[f][0], 1)) for f in b if f in a and b[f][1] >= 100], key=lambda x: -x[1])
        out.append(f"Change since {pts[-2]['date']}: rising " + ", ".join(f"{f} +{c}" for f, c in ch[:4] if c > 0) + "; falling " + ", ".join(f"{f} {c}" for f, c in ch[::-1][:4] if c < 0) + ".")
    big = sorted([r for r in rows if r.get("wk") and r.get("wk") != "Earlier" and (r.get("w") or 0) >= 5 and not r.get("l")], key=lambda r: (-(r.get("w") or 0), -(r.get("players") or 0)))[:8]
    if big: out.append("Best undefeated results: " + "; ".join(f"{r['player']} {r['rec']} {r['faction']} ({r.get('det','')}) at {r.get('event','')} ({r.get('players','?')} players)" for r in big) + ".")
    return "\n".join(out)


def build(X, today, rows, stats):
    facnames = sorted(set(X.SLUG_NAMES.values()))
    items, quiet = collect(X, today, facnames)
    items = enrich(X, items, facnames)
    FACTIONS[:] = facnames
    stats_text = stats_brief(X, stats, rows)
    ai = ai_writeup(X, items, stats_text)
    wr = ai or extractive(items)
    wr["mode"] = "ai" if ai else "extractive"
    wr["ai_status"] = AI_STATUS["status"]
    prev = X.load(NEWS_FILE, {})
    cutoff = (today - dt.timedelta(days=DAYS)).isoformat()
    wk = lambda s: dt.date.fromisoformat(s).isocalendar()[:2]
    # articles: keep everything still inside the 4-week window, newest first
    fresh = [{k: i.get(k) for k in ("source", "date", "title", "link", "cat", "factions")} for i in items]
    seen = {a["link"] for a in fresh}
    fresh += [a for a in prev.get("items", []) if a.get("link") not in seen and a.get("date", "") >= cutoff]
    fresh.sort(key=lambda a: a.get("date", ""), reverse=True)
    dated = {a["link"].rstrip("/"): a["date"] for a in fresh}
    def stamp(pts):
        for p in pts or []: p["date"] = dated.get((p.get("url") or "").rstrip("/"), p.get("date", today.isoformat()))
        return sorted(pts or [], key=lambda p: p.get("date", ""), reverse=True)
    wr["summary"] = stamp(wr.get("summary"))
    for t in wr.get("themes", []): t["points"] = stamp(t["points"])
    for f in wr.get("factions", {}): wr["factions"][f] = stamp(wr["factions"][f])
    # weekly briefs: this week's replaces any earlier one from the same week; older weeks drop off after 4 weeks
    brief = {"date": today.isoformat(), "mode": wr["mode"], "headline": wr.get("headline", ""), "summary": wr["summary"], "themes": wr.get("themes", [])}
    weeks = prev.get("weeks") or ([{"date": prev["date"], "mode": prev.get("mode"), "headline": prev.get("headline", ""), "summary": prev.get("summary", []),
                                    "themes": prev.get("themes", [])}] if prev.get("date") else [])
    weeks = [brief] + [w for w in weeks if w.get("date") and wk(w["date"]) != wk(today.isoformat()) and w["date"] >= cutoff]
    out = {"date": today.isoformat(), "items": fresh, "quiet": quiet, "weeks": weeks[:5], **wr}
    X.save(NEWS_FILE, out)
    print(f"News: {len(items)} relevant articles from {len(FEEDS) - len(quiet)} sources; {len(out['summary'])} headline points.")
    return out
