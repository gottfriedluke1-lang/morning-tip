#!/usr/bin/env python3
"""Stage 1: deterministic data collection (no AI).

Pulls every structured source the briefing needs into data/<date>/. Each step is independent:
a failure is recorded in status.json and the run continues. Nothing here can block an edition.
"""
import concurrent.futures as cf
import datetime
import difflib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (CBB, ESPN, ESPN2, Status, day_dir, edition_date, fetch, load_config,
                    norm, save_json, season_year, strip_html)

CFG = load_config()
D = edition_date()
YDAY = D - datetime.timedelta(days=1)
OUT = day_dir(D)
RAW = os.path.join(OUT, "raw")
ST = Status(os.path.join(OUT, "status.json"))


def step(name):
    def wrap(fn):
        def run(*a, **k):
            try:
                detail = fn(*a, **k)
                ST.ok(name, detail or "")
                return True
            except Exception as e:  # record and keep going
                ST.fail(name, e)
                print(f"[collect] {name} FAILED: {e}", file=sys.stderr)
                return False
        return run
    return wrap


def raw(name, obj):
    save_json(os.path.join(RAW, name + ".json"), obj)


# ---------------------------------------------------------------- Torvik name matching
class Torvik:
    def __init__(self, rows):
        self.rows = {}
        for r in rows:
            self.rows[norm(r[1])] = {"rank": int(r[0]), "team": r[1], "conf": r[2], "rec": r[3],
                                     "adjoe": round(r[4], 1), "oe_rank": r[5],
                                     "adjde": round(r[6], 1), "de_rank": r[7]}
        self.keys = list(self.rows)
        self.misses = set()

    def get(self, *names):
        for n in names:
            if not n:
                continue
            k = norm(n)
            if k in self.rows:
                return self.rows[k]
        for n in names:
            if not n:
                continue
            m = difflib.get_close_matches(norm(n), self.keys, n=1, cutoff=0.88)
            if m:
                return self.rows[m[0]]
        self.misses.add(names[0])
        return None


TORVIK = None


@step("torvik")
def get_torvik():
    global TORVIK
    rows = fetch(f"https://barttorvik.com/{season_year(D)}_team_results.json")
    TORVIK = Torvik(rows)
    raw("torvik", rows)
    return f"{len(rows)} teams"


# ---------------------------------------------------------------- CBB scoreboards
def team_obj(c):
    t = c["team"]
    rec = next((r.get("summary") for r in c.get("records", []) if r.get("type") == "total"), "")
    rank = (c.get("curatedRank") or {}).get("current")
    tv = TORVIK.get(t.get("location"), t.get("shortDisplayName"), t.get("displayName")) if TORVIK else None
    leaders = {}
    for L in c.get("leaders", []) or []:
        if L.get("leaders"):
            a = L["leaders"][0]
            leaders[L["name"]] = {"name": a["athlete"]["displayName"], "value": a.get("displayValue"),
                                  "espn_id": a["athlete"].get("id")}
    return {"id": t.get("id"), "name": t.get("location") or t.get("shortDisplayName"),
            "short": t.get("shortDisplayName"), "abbr": t.get("abbreviation"),
            "conf_id": t.get("conferenceId"), "rank": rank if rank and rank <= 25 else None,
            "record": rec or "", "score": c.get("score"), "winner": c.get("winner"),
            "home": c.get("homeAway") == "home", "torvik": tv, "leaders": leaders}


def game_obj(e):
    c = e["competitions"][0]
    teams = sorted([team_obj(x) for x in c["competitors"]], key=lambda t: t["home"])  # away first
    tv = []
    for b in c.get("broadcasts", []) or []:
        tv += b.get("names", [])
    return {"id": e["id"], "date": e["date"], "name": e.get("name"),
            "status": e["status"]["type"].get("shortDetail"),
            "completed": e["status"]["type"].get("completed"),
            "neutral": c.get("neutralSite"), "tv": tv,
            "note": "; ".join(n.get("headline", "") for n in c.get("notes", []) or []),
            "away": teams[0], "home": teams[1]}


@step("cbb_scoreboards")
def get_scoreboards():
    out = {}
    for label, d in (("yesterday", YDAY), ("today", D)):
        j = fetch(f"{CBB}/scoreboard?dates={d:%Y%m%d}&groups=50&limit=500")
        raw(f"cbb_scoreboard_{label}", j)
        out[label] = [game_obj(e) for e in j.get("events", [])]
    save_json(os.path.join(OUT, "cbb_games.json"), out)
    return f"{len(out['yesterday'])} yesterday, {len(out['today'])} today"


@step("cbb_rankings")
def get_rankings():
    j = fetch(f"{CBB}/rankings")
    polls = []
    for p in j.get("rankings", [])[:2]:
        polls.append({
            "name": p.get("name"), "headline": p.get("headline"), "date": p.get("date"),
            "ranks": [{"rank": r["current"], "prev": r.get("previous"), "trend": r.get("trend"),
                       "team": r["team"].get("location"), "team_id": r["team"].get("id"),
                       "record": r.get("recordSummary"), "points": r.get("points"),
                       "fpv": r.get("firstPlaceVotes")} for r in p.get("ranks", [])],
            "others": [{"team": r["team"].get("location"), "points": r.get("points")} for r in p.get("others", [])],
            "dropped": [r["team"].get("location") for r in p.get("droppedOut", [])],
        })
    save_json(os.path.join(OUT, "cbb_polls.json"), polls)
    return ", ".join(p["name"] for p in polls)


def compact_summary(gid):
    s = fetch(f"{CBB}/summary?event={gid}", tries=2)
    art = s.get("article") or {}
    box = []
    for t in (s.get("boxscore") or {}).get("players", []):
        st = t["statistics"][0]
        rows = []
        for a in st.get("athletes", []):
            if a.get("stats"):
                rows.append({"name": a["athlete"]["displayName"], "id": a["athlete"].get("id"),
                             "pos": (a["athlete"].get("position") or {}).get("abbreviation"),
                             "stats": dict(zip(st["labels"], a["stats"]))})
        box.append({"team": t["team"]["displayName"], "players": rows})
    teamstats = []
    for t in (s.get("boxscore") or {}).get("teams", []):
        teamstats.append({"team": t["team"].get("abbreviation"),
                          "stats": {x["label"]: x.get("displayValue") for x in t.get("statistics", [])}})
    vids = [{"title": v.get("headline"), "url": ((v.get("links") or {}).get("web") or {}).get("href"),
             "duration": v.get("duration")} for v in (s.get("videos") or [])[:4]]
    return {"id": gid, "headline": art.get("headline"), "recap": strip_html(art.get("story"))[:2200],
            "box": box, "team_stats": teamstats, "videos": vids,
            "attendance": (s.get("gameInfo") or {}).get("attendance"),
            "venue": ((s.get("gameInfo") or {}).get("venue") or {}).get("fullName")}


@step("cbb_summaries")
def get_summaries():
    games = (load_json_safe(os.path.join(OUT, "cbb_games.json")) or {}).get("yesterday", [])
    ids = [g["id"] for g in games if g["completed"]][:260]
    out, errs = {}, 0
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(compact_summary, i): i for i in ids}
        for f in cf.as_completed(futs):
            try:
                out[futs[f]] = f.result()
            except Exception:
                errs += 1
    save_json(os.path.join(OUT, "cbb_summaries.json"), out)
    return f"{len(out)} summaries, {errs} failed"


def load_json_safe(p):
    from common import load_json
    return load_json(p)


def team_schedule(team_id, sport="basketball/mens-college-basketball"):
    j = fetch(f"{ESPN}/{sport}/teams/{team_id}/schedule")
    res = []
    for e in j.get("events", []):
        c = e["competitions"][0]
        me = next((x for x in c["competitors"] if str(x["team"]["id"]) == str(team_id)), None)
        op = next((x for x in c["competitors"] if str(x["team"]["id"]) != str(team_id)), None)
        if not me or not op:
            continue
        sc = lambda x: (x.get("score") or {}).get("displayValue") if isinstance(x.get("score"), dict) else x.get("score")
        res.append({"date": e["date"], "id": e["id"], "completed": c["status"]["type"].get("completed"),
                    "home_away": me.get("homeAway"), "opponent": op["team"].get("displayName"),
                    "opp_abbr": op["team"].get("abbreviation"), "us": sc(me), "them": sc(op),
                    "result": "W" if me.get("winner") else ("L" if c["status"]["type"].get("completed") else ""),
                    "status": c["status"]["type"].get("shortDetail"),
                    "note": "; ".join(n.get("headline", "") for n in c.get("notes", []) or []),
                    "tv": [m.get("media", {}).get("shortName") for m in c.get("broadcasts", []) or []]})
    return {"team": (j.get("team") or {}).get("displayName"), "record": (j.get("team") or {}).get("recordSummary"),
            "games": res}


def news(path, since_hours=40, limit=40):
    j = fetch(f"{ESPN}/{path}/news?limit={limit}" if "?" not in path else f"{ESPN}/{path}&limit={limit}")
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=since_hours)
    out = []
    for a in j.get("articles", []):
        pub = a.get("published", "")
        try:
            t = datetime.datetime.fromisoformat(pub.replace("Z", "+00:00"))
        except ValueError:
            continue
        if t < cutoff:
            continue
        m = re.search(r"/id/(\d+)", ((a.get("links") or {}).get("web") or {}).get("href", ""))
        out.append({"published": pub, "type": a.get("type"), "headline": a.get("headline"),
                    "description": a.get("description"), "byline": a.get("byline"),
                    "url": ((a.get("links") or {}).get("web") or {}).get("href"),
                    "story_id": m.group(1) if m else None})
    return out


def story(story_id, max_chars=3500):
    j = fetch(f"https://content.core.api.espn.com/v1/sports/news/{story_id}", tries=2)
    h = j["headlines"][0]
    posts = sorted(set(m.group(0) for m in re.finditer(r"https?://(?:www\.)?(?:twitter|x)\.com/\w+/status/\d+", h.get("story") or "")))
    return {"headline": h.get("headline"), "byline": h.get("byline"), "published": h.get("published"),
            "text": strip_html(h.get("story"))[:max_chars], "embedded_posts": posts}


def with_stories(items, n=6, types=("HeadlineNews", "Story")):
    picked = [a for a in items if a.get("type") in types and a.get("story_id")][:n]
    for a in picked:
        try:
            a["story"] = story(a["story_id"])
        except Exception as e:
            a["story_error"] = str(e)[:120]
    return items


@step("cbb_tracked_teams")
def get_tracked():
    c = CFG["cbb"]
    out = {"favorite": team_schedule(c["favorite_team"]["espn_id"]),
           "favorite_news": with_stories(news(f"basketball/mens-college-basketball/news?team={c['favorite_team']['espn_id']}", 72), 4),
           "coaching_watch": {}}
    for w in c["coaching_watch"]:
        out["coaching_watch"][w["team"]] = {"coach": w["coach"], "note": w["note"], **team_schedule(w["espn_id"])}
    save_json(os.path.join(OUT, "cbb_tracked.json"), out)
    return "ok"


@step("cbb_news")
def get_cbb_news():
    items = news("basketball/mens-college-basketball", 36, 60)
    items = [a for a in items if a["type"] not in ("Preview", "Recap")] + [a for a in items if a["type"] == "Recap"]
    with_stories(items, 14, types=("HeadlineNews", "Story", "Recap"))
    save_json(os.path.join(OUT, "cbb_news.json"), items)
    return f"{len(items)} items"


@step("cbb_ap_tuesday")
def get_ap_context():
    """Tuesdays: each AP team's last ~8 days of results, to explain poll movement."""
    if D.weekday() != 1 and not os.environ.get("FORCE_AP"):
        return "not Tuesday, skipped"
    from common import load_json
    polls = load_json(os.path.join(OUT, "cbb_polls.json"), [])
    ap = next((p for p in polls if "AP" in (p.get("name") or "")), None)
    if not ap:
        raise RuntimeError("AP poll missing")
    since = D - datetime.timedelta(days=9)
    out = {}

    def one(r):
        s = team_schedule(r["team_id"])
        recent = [g for g in s["games"] if g["completed"] and g["date"][:10] >= since.isoformat()]
        return r["team"], recent

    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for team, recent in ex.map(one, ap["ranks"]):
            out[team] = recent
    save_json(os.path.join(OUT, "cbb_ap_week.json"), out)
    return f"{len(out)} teams"


# ---------------------------------------------------------------- pro sports
def standings(path, query=""):
    j = fetch(f"{ESPN2}/{path}/standings{query}")
    groups = []

    def walk(node):
        if node.get("standings", {}).get("entries"):
            rows = []
            for en in node["standings"]["entries"]:
                stt = {s["name"]: s.get("displayValue") for s in en.get("stats", [])}
                rows.append({"team": en["team"].get("displayName"), "abbr": en["team"].get("abbreviation"), **stt})
            groups.append({"name": node.get("name"), "rows": rows})
        for ch in node.get("children", []) or []:
            walk(ch)

    walk(j)
    return groups


def team_sched_simple(sport, team, last=10, nxt=4):
    j = fetch(f"{ESPN}/{sport}/teams/{team}/schedule")
    done, todo = [], []
    for e in j.get("events", []):
        c = e["competitions"][0]
        sc = lambda x: (x.get("score") or {}).get("displayValue") if isinstance(x.get("score"), dict) else x.get("score")
        line = {"date": e["date"], "id": e["id"], "name": e.get("name"), "status": c["status"]["type"].get("shortDetail"),
                "teams": [{"abbr": x["team"].get("abbreviation"), "home": x.get("homeAway") == "home",
                           "score": sc(x), "winner": x.get("winner")} for x in c["competitors"]],
                "tv": [m.get("media", {}).get("shortName") for m in c.get("broadcasts", []) or []]}
        (done if c["status"]["type"].get("completed") else todo).append(line)
    return {"record": (j.get("team") or {}).get("recordSummary"), "last": done[-last:], "next": todo[:nxt]}


def pro_summary(sport, gid):
    s = fetch(f"{ESPN}/{sport}/summary?event={gid}", tries=2)
    art = s.get("article") or {}
    vids = [{"title": v.get("headline"), "url": ((v.get("links") or {}).get("web") or {}).get("href")}
            for v in (s.get("videos") or [])[:3]]
    return {"headline": art.get("headline"), "recap": strip_html(art.get("story"))[:2500], "videos": vids}


def recent_game_summary(sched, sport, hours=40):
    out = []
    now = datetime.datetime.now(datetime.timezone.utc)
    for g in sched["last"][-2:]:
        try:
            t = datetime.datetime.fromisoformat(g["date"].replace("Z", "+00:00"))
        except ValueError:
            continue
        if (now - t).total_seconds() < hours * 3600:
            try:
                out.append({"game": g, **pro_summary(sport, g["id"])})
            except Exception as e:
                out.append({"game": g, "error": str(e)[:120]})
    return out


@step("nhl")
def get_nhl():
    p = CFG["pro"]["nhl"]
    sched = team_sched_simple("hockey/nhl", p["team"], 10, 4)
    out = {"schedule": sched, "recent": recent_game_summary(sched, "hockey/nhl"),
           "news": with_stories(news(f"hockey/nhl/news?team={p['team']}", 48), 4)}
    try:
        st = fetch("https://api-web.nhle.com/v1/standings/now")
        out["standings_east"] = [{
            "team": r["teamAbbrev"]["default"], "div": r["divisionAbbrev"], "div_seq": r["divisionSequence"],
            "wc_seq": r["wildcardSequence"], "gp": r["gamesPlayed"], "w": r["wins"], "l": r["losses"],
            "otl": r["otLosses"], "pts": r["points"], "pct": round(r["pointPctg"], 3), "rw": r["regulationWins"],
            "gf": r["goalFor"], "ga": r["goalAgainst"],
            "l10": f'{r["l10Wins"]}-{r["l10Losses"]}-{r["l10OtLosses"]}',
            "streak": f'{r.get("streakCode", "")}{r.get("streakCount", "")}'}
            for r in st["standings"] if r["conferenceAbbrev"] == "E"]
    except Exception as e:
        out["standings_error"] = str(e)[:150]
    try:
        cs = fetch(f"https://api-web.nhle.com/v1/club-stats/{p['nhl_abbrev']}/now")
        out["skaters"] = sorted([{"name": f'{s["firstName"]["default"]} {s["lastName"]["default"]}',
                                  "gp": s["gamesPlayed"], "g": s["goals"], "a": s["assists"], "p": s["points"],
                                  "pm": s["plusMinus"], "ppg": s.get("powerPlayGoals"),
                                  "toi_min": round(s.get("avgTimeOnIcePerGame", 0) / 60, 1)}
                                 for s in cs.get("skaters", [])], key=lambda x: -x["p"])[:16]
        out["goalies"] = [{"name": f'{g["firstName"]["default"]} {g["lastName"]["default"]}', "gp": g["gamesPlayed"],
                           "rec": f'{g["wins"]}-{g["losses"]}-{g["overtimeLosses"]}',
                           "sv": round(g.get("savePercentage", 0), 3), "gaa": round(g.get("goalsAgainstAverage", 0), 2)}
                          for g in cs.get("goalies", [])]
    except Exception as e:
        out["stats_error"] = str(e)[:150]
    save_json(os.path.join(OUT, "nhl.json"), out)
    return "ok"


@step("nfl")
def get_nfl():
    p = CFG["pro"]["nfl"]
    sched = team_sched_simple("football/nfl", p["team"], 18, 3)
    out = {"schedule": sched, "recent": recent_game_summary(sched, "football/nfl", 80),
           "standings": [g for g in standings("football/nfl") if "National" in (g["name"] or "")],
           "news": with_stories(news(f"football/nfl/news?team={p['team']}", 48), 5),
           "league_news": news("football/nfl", 30, 30)}
    save_json(os.path.join(OUT, "nfl.json"), out)
    return "ok"


@step("nba")
def get_nba():
    p = CFG["pro"]["nba"]
    sched = team_sched_simple("basketball/nba", p["team"], 10, 4)
    out = {"schedule": sched, "recent": recent_game_summary(sched, "basketball/nba"),
           "standings": [g for g in standings("basketball/nba") if "Western" in (g["name"] or "")],
           "news": with_stories(news(f"basketball/nba/news?team={p['team']}", 48), 4)}
    try:
        pid = p["player"]["espn_id"]
        a = fetch(f"https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{pid}/overview")
        out["player_overview"] = {"stats": a.get("statistics"), "news": [
            {"headline": n.get("headline"), "published": n.get("published"),
             "url": ((n.get("links") or {}).get("web") or {}).get("href")} for n in (a.get("news") or [])[:6]],
            "gamelog": a.get("gameLog")}
    except Exception as e:
        out["player_error"] = str(e)[:150]
    save_json(os.path.join(OUT, "nba.json"), out)
    return "ok"


@step("mlb")
def get_mlb():
    p = CFG["pro"]["mlb"]
    out = {"news": with_stories(news(f"baseball/mlb/news?team={p['team']}", 60), 5),
           "league_news": news("baseball/mlb", 30, 30)}
    save_json(os.path.join(OUT, "mlb.json"), out)
    return f"{len(out['news'])} items"


@step("epl")
def get_epl():
    p = CFG["pro"]["epl"]
    tid = p["team_id"]
    out = {"table": standings("soccer/eng.1"), "news": with_stories(news(f"soccer/eng.1/news?team={tid}", 60), 4)}
    fixtures = []
    # ESPN soccer scoreboards reject date ranges, so ask one day at a time (-4 .. +10 days).
    days = [D + datetime.timedelta(days=k) for k in range(-4, 11)]
    jobs = [(comp, d) for comp in ("eng.1", "uefa.champions", "uefa.europa", "uefa.europa.conf", "eng.league_cup", "eng.fa")
            for d in days]

    def one(job):
        comp, d = job
        found = []
        try:
            j = fetch(f"{ESPN}/soccer/{comp}/scoreboard?dates={d:%Y%m%d}", tries=1)
        except Exception:
            return found
        for e in j.get("events", []):
            c = e["competitions"][0]
            if any(str(x["team"]["id"]) == str(tid) for x in c["competitors"]):
                found.append({"comp": comp, "date": e["date"], "name": e.get("name"),
                              "status": c["status"]["type"].get("shortDetail"), "id": e["id"],
                              "score": [f'{x["team"].get("abbreviation")} {x.get("score")}' for x in c["competitors"]]})
        return found

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        for found in ex.map(one, jobs):
            fixtures += found
    fixtures = list({f["id"]: f for f in fixtures}.values())
    out["fixtures"] = sorted(fixtures, key=lambda f: f["date"])
    for f in out["fixtures"]:
        if "FT" in (f["status"] or "") or "Final" in (f["status"] or ""):
            try:
                f["report"] = pro_summary(f"soccer/{f['comp']}", f["id"])
            except Exception:
                pass
    save_json(os.path.join(OUT, "epl.json"), out)
    return f"{len(fixtures)} fixtures"


@step("golf")
def get_golf():
    out = {"news": news("golf/pga", 48, 20)}
    j = fetch(f"{ESPN}/golf/pga/scoreboard")
    evs = []
    for e in j.get("events", []):
        c = (e.get("competitions") or [{}])[0]
        lb = []
        for x in (c.get("competitors") or [])[:12]:
            lb.append({"pos": (x.get("status") or {}).get("position", {}).get("displayName") if isinstance(x.get("status"), dict) else None,
                       "name": (x.get("athlete") or {}).get("displayName"), "score": x.get("score")})
        evs.append({"name": e.get("name"), "date": e.get("date"), "status": (e.get("status") or {}).get("type", {}).get("detail"),
                    "leaders": lb})
    out["events"] = evs
    save_json(os.path.join(OUT, "golf.json"), out)
    return f"{len(evs)} events"


if __name__ == "__main__":
    get_torvik()
    get_scoreboards()
    get_rankings()
    get_summaries()
    get_tracked()
    get_cbb_news()
    get_ap_context()
    for fn in (get_nhl, get_nfl, get_nba, get_mlb, get_epl, get_golf):
        fn()
    if TORVIK and TORVIK.misses:
        save_json(os.path.join(OUT, "torvik_unmatched.json"), sorted(TORVIK.misses))
    bad = [k for k, v in ST.steps.items() if not v["ok"]]
    print(f"[collect] done for {D}. failed steps: {bad or 'none'}")
