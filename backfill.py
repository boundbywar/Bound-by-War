"""One-off: fill data/history.json with a reading for every Wednesday of 11th edition.

Each point matches the weekly ones: Listhammer's win rates over the 4 weeks ending that
Wednesday, GTs only and GTs + RTTs. Runs inside the weekly rebuild's browser until it
succeeds (max 3 tries), and records what it found in data/listhammer_probe.json."""
import re, json, datetime as dt

EDITION_START = dt.date(2026, 6, 24)   # first Wednesday after 11th edition launched (June 2026)
PROBE = "data/listhammer_probe.json"
FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%b %d, %Y", "%d %b %Y"]


def wednesdays(start, end):
    d = start + dt.timedelta(days=(2 - start.weekday()) % 7)
    while d <= end:
        yield d; d += dt.timedelta(days=7)


def header(page):
    t = page.inner_text("body")[:600]
    m = re.search(r"·\s*([^\n]+?\d{4})", t)
    return m.group(1).strip() if m else ""


def probe(page):
    """Describe the date-range control so it can be adjusted if Listhammer changes it."""
    info = {"header": header(page), "options": [], "date_inputs": 0, "inputs": []}
    try:
        cb = page.get_by_role("combobox").first
        cb.click(); page.wait_for_timeout(800)
        info["options"] = [o.inner_text().strip() for o in page.get_by_role("option").all()][:30]
        page.keyboard.press("Escape")
    except Exception as e:
        info["combobox_error"] = str(e)[:120]
    info["inputs"] = page.evaluate("()=>[...document.querySelectorAll('input')].map(i=>({type:i.type,name:i.name,ph:i.placeholder,aria:i.getAttribute('aria-label')}))")[:20]
    info["date_inputs"] = sum(1 for i in info["inputs"] if i["type"] == "date")
    return info


def open_custom(page, info):
    """Switch the range control to a custom range if it offers one."""
    if info["date_inputs"] >= 2: return True
    opt = next((o for o in info["options"] if re.search(r"custom|choose|pick|range|dates", o, re.I)), None)
    if not opt: return False
    page.get_by_role("combobox").first.click(); page.wait_for_timeout(500)
    page.get_by_role("option", name=opt).first.click(); page.wait_for_timeout(1200)
    n = page.evaluate("()=>document.querySelectorAll('input[type=date]').length")
    if n >= 2: return True
    txt = page.evaluate("()=>[...document.querySelectorAll('input')].filter(i=>/from|start|to|end|date/i.test((i.name||'')+(i.placeholder||'')+(i.getAttribute('aria-label')||''))).length")
    return txt >= 2


def set_dates(page, a, b):
    loc = page.locator("input[type=date]")
    if loc.count() < 2:
        loc = page.locator("input").filter(has_not=page.locator("[type=search]"))
        cands = [i for i in range(loc.count()) if re.search(r"from|start|to|end|date", (loc.nth(i).get_attribute("name") or "") + (loc.nth(i).get_attribute("placeholder") or "") + (loc.nth(i).get_attribute("aria-label") or ""), re.I)]
        if len(cands) < 2: return False
        first, second = loc.nth(cands[0]), loc.nth(cands[1])
    else:
        first, second = loc.nth(0), loc.nth(1)
    for fmt in FORMATS:
        try:
            first.fill(a.strftime(fmt)); second.fill(b.strftime(fmt)); second.press("Enter")
            page.wait_for_timeout(2500)
            h = header(page)
            if str(b.day) in h and b.strftime("%b") in h: return True
        except Exception:
            continue
    return False


def run(page, X, wr_table, click_text, stats_js, today, state):
    tries = state.get("backfill_tries", 0)
    if state.get("backfill_done") or tries >= 3: return
    state["backfill_tries"] = tries + 1
    page.goto("https://listhammer.info/stats", wait_until="networkidle", timeout=60000)
    info = probe(page)
    hist = X.load("data/history.json", [])
    have = {h["date"] for h in hist}
    first_real = min(have) if have else today.isoformat()
    added, notes = 0, []
    if open_custom(page, info):
        for w in wednesdays(EDITION_START, dt.date.fromisoformat(first_real) - dt.timedelta(days=1)):
            if w.isoformat() in have: continue
            try:
                if not set_dates(page, w - dt.timedelta(days=27), w):
                    notes.append(f"{w}: dates not accepted"); continue
                click_text(page, "GTs"); gt = page.evaluate(stats_js)
                click_text(page, "GTs + RTTs"); al = page.evaluate(stats_js)
                if not al["tables"] or len(al["tables"][0]["rows"]) < 10: notes.append(f"{w}: too few rows"); continue
                g, _ = wr_table(gt); a, _ = wr_table(al)
                hist.append({"date": w.isoformat(), "lists": {}, "backfill": True,
                             "gt": {X.norm_fac(r[0]): [r[1], r[3]] for r in g},
                             "al": {X.norm_fac(r[0]): [r[1], r[3]] for r in a}})
                added += 1
            except Exception as e:
                notes.append(f"{w}: {str(e)[:80]}")
    else:
        notes.append("No custom date range found on Listhammer's stats page")
    if added:
        X.save("data/history.json", sorted(hist, key=lambda h: h["date"]))
    if added >= 5: state["backfill_done"] = True
    info.update({"added": added, "notes": notes[:40], "run": today.isoformat()})
    X.save(PROBE, info)
    print(f"Backfill: added {added} weekly readings; {len(notes)} notes. Probe saved to {PROBE}.")
