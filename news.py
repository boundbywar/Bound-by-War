"""Bound by War weekly news: reads the full articles from a wide set of 40k sources, keeps the
competitive-relevant ones, and turns what they say into the Pros page, the Meta page summary and
per-faction news. Uses Google AI (GEMINI_API_KEY) when set; otherwise writes an extractive summary
from the articles' own sentences. Output: data/news.json."""
import json, os, re, html, datetime as dt
from collections import Counter, defaultdict

NEWS_FILE = "data/news.json"
AI_STATUS = {"status": "not run"}
DAYS = 14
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
            got = [i for i in got if not OTHER_GAMES.search(i["title"])]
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
    prompt = ("You write the weekly competitive Warhammer 40,000 news page for a UK team website. Use ONLY the articles and stats below; never add facts from memory. "
              "British English, plain and specific (numbers, factions, detachments, players, events). Ignore anything that is not competitive 40k. "
              "Every point must cite the URL of the article it comes from, exactly as given. Return JSON only, in this shape:\n"
              '{"headline": "one punchy sentence on the biggest story of the week", '
              '"summary": [{"text": "...", "url": "..."}] (3-5 points: the most important things a competitive player should know this week), '
              '"themes": [{"title": "Rules and balance | Results and winning lists | Analysis and tactics | News", "points": [{"text": "...", "url": "..."}]}], '
              '"factions": {"Exact faction name": [{"text": "...", "url": "..."}]} (only factions the articles actually discuss)}\n\n'
              f"THIS WEEK'S STATS (from Listhammer):\n{stats_text}\n\nARTICLES:\n{src}")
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
            if u in ok and p.get("text"): out.append({"text": clean(p["text"]).replace("**", ""), "url": ok[u]["link"], "source": ok[u]["source"]})
        return out
    res = {"headline": clean(data.get("headline", "")), "summary": keep(data.get("summary")),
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
def build(X, today, rows, stats):
    facnames = sorted(set(X.SLUG_NAMES.values()))
    items, quiet = collect(X, today, facnames)
    items = enrich(X, items, facnames)
    stats_text = ""
    if stats:
        stats_text = (f"Winning lists (last 3 weekends): {stats.get('lists')} from {stats.get('events')} events; most by faction: "
                      + ", ".join(f"{f} {n}" for f, n in stats.get("top", [])) + f". Most common build: {stats['build'][0][0]} {stats['build'][0][1]} ({stats['build'][1]} lists). "
                      + "Top win rates: " + ", ".join(f"{w[0]} {w[1]}%" for w in stats.get("top_wr", [])) + ".")
    ai = ai_writeup(X, items, stats_text)
    wr = ai or extractive(items)
    wr["mode"] = "ai" if ai else "extractive"
    wr["ai_status"] = AI_STATUS["status"]
    out = {"date": today.isoformat(), "items": [{k: i.get(k) for k in ("source", "date", "title", "link", "cat", "factions")} for i in items],
           "quiet": quiet, **wr}
    X.save(NEWS_FILE, out)
    print(f"News: {len(items)} relevant articles from {len(FEEDS) - len(quiet)} sources; {len(out['summary'])} headline points.")
    return out
