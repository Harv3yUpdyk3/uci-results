#!/usr/bin/env python3
"""Reads the UCI website and writes uci.json for the Tronbyt app.

Usage: python3 update.py uci.json [--today YYYY-MM-DD]
Standard library only. If anything goes wrong the old file is left alone, so
the display keeps its last good results. A brief UCI outage only warns; a
changed page or a refused request fails, so that someone looks.
"""
import argparse, datetime as dt, html, json, os, re, sys, time, unicodedata
import urllib.error, urllib.parse, urllib.request

BASE = "https://www.uci.org"
CALENDAR = "/calendar/road/2ruOnavHX0dMGTCRozdYAU"
# Known season pages. Newer seasons are picked up from the UCI calendar page.
HUBS = {
    ("M", 2026): "/competition-hub/2026-uci-worldtour/3jXNP71HmIxzM6q5heTqNZ",
    ("W", 2026): "/competition-hub/2026-uci-womens-worldtour/6LnilgjMX1hpP07gDyBbGN",
    ("M", 2027): "/competition-hub/2027-uci-worldtour/1U4b8Zq4gvzKFIamygq8Zw",
    ("W", 2027): "/competition-hub/2027-uci-womens-worldtour/3l9WW2aKOWDNgwyU04QFeH",
}
# Sponsor-heavy names, shortened for a 64 pixel wide display.
SHORT = [
    (r"Santos Tour Down Under", "Tour Down Under"),
    (r"Mapei Cadel Evans.*", "Cadel Evans Race"),
    (r"Dwars door Vlaanderen.*", "Dwars door Vlaanderen"),
    (r"In Flanders Fields.*", "In Flanders Fields"),
    (r"Ronde [Vv]an Brugge.*", "Ronde van Brugge"),
    (r"Trofeo Alfredo Binda.*", "Trofeo Binda"),
    (r"Tour de France Femmes.*", "TdF Femmes"),
    (r"Paris-Roubaix Femmes.*|Paris-Roubaix.*", "Paris-Roubaix"),
    (r"Vuelta España Femenina.*", "Vuelta Femenina"),
    (r"La Vuelta Ciclista a España", "La Vuelta"),
    (r"Volta Ciclista a Catalunya", "Volta a Catalunya"),
    (r"DSSK.*", "San Sebastian"),
    (r"Lloyds Tour of Britain.*", "Tour of Britain"),
    (r"Tour Auvergne.*", "Tour Auvergne-RA"),
    (r"Amstel Gold Race.*", "Amstel Gold Race"),
    (r"Grand Prix Cycliste de (.*)", r"GP \1"),
    (r"Bretagne Classic.*", "Bretagne Classic"),
    (r"Classic Lorient.*", "Classic Lorient"),
    (r"Itzulia.*", "Itzulia"),
    (r"Tour of Chongming.*", "Chongming Island"),
    (r"Milano.Sanremo.*", "Milano-Sanremo"),
    (r"Omloop.*", "Omloop Nieuwsblad"),
    (r"(.*?) (?:Donne|Femmes|Women|Feminas|Féminin)$", r"\1"),
]


def plain(s):
    """The display's small fonts only have basic letters: POGAČAR -> POGACAR."""
    s = s.translate(str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ß": "ss",
                                   "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "’": "'"}))
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def get(path, tries=3):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "race-leaderboard/1.0"})
    for n in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError):
            if n == tries - 1:
                raise
            time.sleep(3 * (n + 1))


def props(page, component):
    m = re.search(r'data-component="%s"[^>]*?data-props="([^"]*)"' % component, page, re.S)
    if not m:
        raise ValueError("UCI page changed: no %s" % component)
    return json.loads(html.unescape(m[1]))


def short(name):
    name = name.strip()
    for pat, rep in SHORT:
        new = re.sub("^(?:%s)$" % pat, rep, name)
        if new != name:
            return new
    return name


def parse_dates(s):
    """'27 Feb 2027', '19 Jan - 24 Jan 2027' -> (start, end)"""
    parts = [p.strip() for p in s.split(" - ")]
    end = dt.datetime.strptime(parts[-1], "%d %b %Y").date()
    if len(parts) == 1:
        return end, end
    p = parts[0]
    if not re.search(r"\d{4}$", p):
        p += " %d" % end.year
    start = dt.datetime.strptime(p, "%d %b %Y").date()
    return (start.replace(year=start.year - 1) if start > end else start), end


def find_hubs(year):
    hubs = {k: v for k, v in HUBS.items() if k[1] in (year - 1, year, year + 1)}
    for link in props(get(CALENDAR), "CalendarModule").get("featuredCompetitionLinks") or []:
        m = re.fullmatch(r"(\d{4}) UCI (Women.s )?WorldTour", link["title"].strip())
        if m:
            hubs.setdefault(("W" if m[2] else "M", int(m[1])), link["url"])
    return hubs


def races(gender, hub):
    found = {}
    for tab in props(get(hub), "HubsModule")["tabs"]["tabs"]:
        if tab["slug"] != "races-results":
            continue
        m = re.search(r'data-prop-months="([^"]*)"', tab["content"])
        for month in json.loads(html.unescape(m[1])):
            for day in month["items"]:
                for it in day["items"]:
                    start, end = parse_dates(it["dates"])
                    url = it["detailsLink"]["url"]
                    found[url] = {"g": gender, "name": short(it["name"]), "country": it["country"],
                                  "start": start, "end": end, "url": url}
    if not found:
        raise ValueError("UCI page changed: no races on %s" % hub)
    return list(found.values())


def top(event, label, n):
    q = urllib.parse.urlencode({"discipline": "ROA", "raceType": event["raceType"], "raceName": label})
    rows = []
    for r in json.loads(get("/api/calendar/results/%s?%s" % (event["eventCode"], q))).get("results") or []:
        v = r["values"]
        if str(v.get("rank", "")).isdigit() and v.get("lastname"):
            rows.append({"rank": int(v["rank"]), "name": plain(v["lastname"].strip()),
                         "nat": v.get("nationality") or "", "time": (v.get("result") or "").strip()})
    rows.sort(key=lambda r: r["rank"])
    return add_gaps(rows[:n])


def secs(t):
    try:
        out = 0.0
        for p in t.lstrip("+").split(":"):
            out = out * 60 + float(p)
        return out
    except ValueError:
        return None


def add_gaps(rows):
    """The UCI gives later riders either a full time or a '+gap'. Make them all gaps."""
    lead = secs(rows[0]["time"]) if rows else None
    for i, r in enumerate(rows):
        t = secs(r["time"])
        if i == 0 or t is None or lead is None:
            r["gap"] = r["time"] if i == 0 else ""
            continue
        # A time shorter than the winner's can only be a gap ("00:01:00").
        g = int(t if r["time"].startswith("+") or t < lead else t - lead)
        if g == 0:
            r["gap"] = "s.t."
        elif g >= 3600:
            r["gap"] = "+%d:%02d:%02d" % (g // 3600, g % 3600 // 60, g % 60)
        else:
            r["gap"] = "+%d:%02d" % (g // 60, g % 60)
    return rows


def for_gender(groups, gender):
    """A few races put men and women on one page; keep only the right ones."""
    def g(label):
        l = label.lower()
        return "W" if re.search(r"\bwom[ae]n|femmes|donne", l) else "M" if re.search(r"\bmen\b", l) else None
    marked = [x for x in groups if g(x["label"])]
    return [x for x in groups if g(x["label"]) == gender] if marked else groups


def right_page(d, race):
    """The UCI calendar sometimes links a women's race to the men's page, or the reverse."""
    info = d["competitionDetails"]
    cls = info["competitionClass"] or ""
    women, men = "WWT" in cls, "UWT" in cls
    return (women == men or women == (race["g"] == "W")) and parse_dates(info["dates"]) == (race["start"], race["end"])


def details(race):
    d = props(get(race["url"]), "CompetitionDetailsModule")
    if right_page(d, race):
        return d
    # The matching race usually has a neighbouring number.
    base, num = race["url"].rsplit("/", 1)
    for step in (1, -1, 2, -2, 3, -3):
        try:
            d = props(get("%s/%d" % (base, int(num) + step), tries=1), "CompetitionDetailsModule")
            name = short(d["competitionDetails"]["name"])
            if name == race["name"] and right_page(d, race):
                return d
        except (OSError, ValueError, KeyError, TypeError):
            pass
    print("warning: UCI links the wrong page for %s (%s)" % (race["name"], race["g"]), file=sys.stderr)
    return None


def results(race):
    """Latest stage and overall, or the final result. None if nothing is posted yet."""
    d = details(race)
    if not d:
        return None
    groups = for_gender((d.get("results") or {}).get("accordion") or [], race["g"])
    final, stages = None, []
    for grp in groups:
        ev = {e["title"]: e for e in grp["results"]}
        m = re.search(r"(?:stage\s*(\d+)([a-z]?))|(prologue)", grp["label"], re.I)
        if m:
            stages.append((0 if m[3] else int(m[1]), (m[2] or "").lower(), grp["label"], ev))
        elif "General Classification" in ev:
            final = (grp["label"], ev["General Classification"])
    out = {}
    if final:
        out["overall"] = top(final[1], final[0], 3)
    for num, sub, label, ev in sorted(stages, key=lambda s: s[:2], reverse=True):
        if "stage_top" not in out and "Stage Classification" in ev:
            rows = top(ev["Stage Classification"], label, 3)
            if rows:
                out["stage"], out["stage_top"] = "Prologue" if num == 0 else "Stage %d%s" % (num, sub), rows
        if not out.get("overall") and "Stage General Classification" in ev:
            out["overall"] = top(ev["Stage General Classification"], label, 3)
        if out.get("stage_top") and out.get("overall"):
            break
    out["final"] = bool(final and out.get("overall"))
    return out if out.get("overall") or out.get("stage_top") else None


def public(r):
    return {"name": plain(r["name"]), "country": r["country"], "start": r["start"].isoformat(), "end": r["end"].isoformat(),
            "stage_race": r["start"] != r["end"]}


def build(today):
    hubs, out = find_hubs(today.year), {}
    for g, key in (("M", "men"), ("W", "women")):
        season = sorted((r for (hg, y), u in hubs.items() if hg == g for r in races(g, u)), key=lambda r: (r["start"], r["end"]))
        latest = None
        started = sorted((r for r in season if r["start"] <= today), key=lambda r: (min(r["end"], today), r["start"]), reverse=True)
        for r in started[:4]:  # step back if the newest race has no results yet
            res = results(r)
            if res:
                latest = dict(public(r), **res)
                break
        if started and not latest:
            raise ValueError("no results found for any recent %s race" % key)
        out[key] = {"latest": latest, "next": [public(r) for r in season if r["start"] >= today][:5]}
        if not out[key]["next"] and today.month < 10:
            raise ValueError("no upcoming %s races found" % key)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--today", type=dt.date.fromisoformat, default=dt.datetime.now(dt.timezone.utc).date())
    a = ap.parse_args()
    data = build(a.today)
    # Changes once a month, so the file is saved at least that often. GitHub
    # stops scheduled jobs after 60 days without a commit, and winter is longer.
    data["month"] = a.today.strftime("%Y-%m")
    try:
        old = json.load(open(a.out))
        old.pop("updated", None)
    except (OSError, ValueError):
        old = None
    if old == data:
        print("no change")
        return
    data["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    with open(a.out + ".tmp", "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(a.out + ".tmp", a.out)
    print("updated", a.out)


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        if e.code < 500:
            raise  # refused or moved: needs a person
        print("::warning::UCI site error %d, keeping the last results" % e.code)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        print("::warning::UCI site not reachable (%s), keeping the last results" % e)
