#!/usr/bin/env python3
"""Stage 1b: turn collected JSON into data/<date>/facts.md, the single file the writer works from.

Also ranks last night's games and tonight's slate, finds highlight-video candidates, and
resolves profile links for the names most likely to appear. Each part is optional.
"""
import datetime
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Status, day_dir, edition_date, fmt_time, load_config, load_json, save_json, season_year, to_et
import links
import media

CFG = load_config()
D = edition_date()
OUT = day_dir(D)
ST = Status(os.path.join(OUT, "status.json"))
POWER = set(str(x) for x in CFG["cbb"]["power_conference_ids"])
FAV = str(CFG["cbb"]["favorite_team"]["espn_id"])
WATCH = {str(w["espn_id"]): w for w in CFG["cbb"]["coaching_watch"]}
NATIONAL = set(CFG["national_tv"])
LINK_BUDGET_S = int(os.environ.get("LINK_BUDGET_S", "200"))
lines = []


def w(s=""):
    lines.append(s)


def tr(t):
    return (t.get("torvik") or {}).get("rank") or 400


def tlabel(t):
    r = f"#{t['rank']} " if t.get("rank") else ""
    tv = t.get("torvik")
    tk = f" T{tv['rank']}" if tv else ""
    return f"{r}{t['name']} ({t['record']}{tk})"


def losses(rec):
    try:
        return int(rec.split("-")[1])
    except Exception:
        return 9


def wins(rec):
    try:
        return int(rec.split("-")[0])
    except Exception:
        return 0


def final_interest(g):
    a, h = g["away"], g["home"]
    if not a.get("conf_id") or not h.get("conf_id"):
        nond1 = True
    else:
        nond1 = False
    win, lose = (a, h) if a.get("winner") else (h, a)
    s = max(0, 130 - min(tr(a), tr(h))) + max(0, 90 - max(tr(a), tr(h))) / 2
    if lose.get("rank"):
        s += 60
    if a.get("rank") and h.get("rank"):
        s += 40
    if tr(win) - tr(lose) >= 60 and tr(lose) <= 120:
        s += 60
    try:
        margin = abs(int(a["score"]) - int(h["score"]))
    except Exception:
        margin = 99
    if margin <= 3:
        s += 15
    if "OT" in (g["status"] or ""):
        s += 10
    for t in (a, h):
        if t["id"] == FAV:
            s += 400
        if t["id"] in WATCH:
            s += 120
        if losses(t["record"]) == 0 and wins(t["record"]) >= 6:
            s += 15
        try:
            if float((t["leaders"].get("points") or {}).get("value") or 0) >= 30:
                s += 25
        except ValueError:
            pass
    if nond1:
        s -= 80
    return round(s), margin


def slate_interest(g):
    a, h = g["away"], g["home"]
    s = max(0, 130 - min(tr(a), tr(h))) + max(0, 110 - max(tr(a), tr(h)))
    if a.get("rank"):
        s += 25
    if h.get("rank"):
        s += 25
    if tr(a) < 150 and tr(h) < 150:
        s += max(0, 40 - abs(tr(a) - tr(h)) / 2)
    for t in (a, h):
        if t["id"] == FAV:
            s += 500
        if t["id"] in WATCH:
            s += 90
        if losses(t["record"]) == 0 and wins(t["record"]) >= 5:
            s += 25
    if any(n in NATIONAL for n in g["tv"]):
        s += 15
    if not a.get("conf_id") or not h.get("conf_id"):
        s -= 120
    return round(s)


def box_lines(summ, top=7):
    out = []
    for team in summ.get("box", []):
        out.append(f"  {team['team']}:")
        for p in sorted(team["players"], key=lambda r: -int(r["stats"].get("PTS", "0") or 0))[:top]:
            s = p["stats"]
            out.append(f"    {p['name']} ({p.get('pos') or ''}) espn_id={p['id']}: {s.get('PTS')} pts, {s.get('FG')} FG, "
                       f"{s.get('3PT')} 3PT, {s.get('FT')} FT, {s.get('REB')} reb, {s.get('AST')} ast, {s.get('TO')} to, {s.get('MIN')} min")
    for t in summ.get("team_stats", []):
        st = t["stats"]
        keys = ["FG", "Field Goal %", "3PT", "FT", "Rebounds", "Offensive Rebounds", "Assists", "Turnovers", "Steals",
                "Points Off Turnovers", "Points in Paint", "Largest Lead"]
        out.append(f"  {t['team']} team: " + "; ".join(f"{k}={st.get(k)}" for k in keys if st.get(k)))
    return out


def section_cbb():
    games = load_json(os.path.join(OUT, "cbb_games.json"), {}) or {}
    summ = load_json(os.path.join(OUT, "cbb_summaries.json"), {}) or {}
    y = [g for g in games.get("yesterday", []) if g["completed"]]
    for g in y:
        g["interest"], g["margin"] = final_interest(g)
    y.sort(key=lambda g: -g["interest"])
    w(f"## CBB: last night ({(D - datetime.timedelta(days=1)):%A %b %d}) — {len(y)} finals, sorted by interest score")
    w("Format: away @ home, final, (record after game, T = Bart Torvik rank). Leading scorers in [brackets].")
    for g in y:
        a, h = g["away"], g["home"]
        lp = lambda t: f"[{t['leaders']['points']['name']} {t['leaders']['points']['value']}]" if t["leaders"].get("points") else ""
        flag = []
        if a.get("winner") and tr(a) - tr(h) >= 60 and tr(h) <= 120 or h.get("winner") and tr(h) - tr(a) >= 60 and tr(a) <= 120:
            flag.append("UPSET by Torvik")
        if (a.get("rank") and not a.get("winner")) or (h.get("rank") and not h.get("winner")):
            flag.append("RANKED TEAM LOST")
        w(f"- [{g['interest']}] {tlabel(a)} {a['score']} {lp(a)} @ {tlabel(h)} {h['score']} {lp(h)} | {g['status']}"
          f"{' | ' + g['note'] if g['note'] else ''}{' | ' + ', '.join(flag) if flag else ''} | game_id={g['id']}")
    w()
    w("## CBB: recaps and box scores for the 22 most interesting finals")
    for g in y[:22]:
        s = summ.get(g["id"])
        if not s:
            continue
        w(f"### {g['away']['name']} {g['away']['score']} @ {g['home']['name']} {g['home']['score']} — {s.get('headline') or ''}")
        if s.get("venue"):
            w(f"Venue: {s['venue']}; attendance {s.get('attendance')}")
        w(s.get("recap") or "(no recap)")
        full = g["away"]["id"] == FAV or g["home"]["id"] == FAV or g["away"]["id"] in WATCH or g["home"]["id"] in WATCH
        lines.extend(box_lines(s, 14 if full else 5))
        for v in s.get("videos", []):
            w(f"  ESPN clip: {v['title']} — {v['url']}")
        w()
    return y


def section_slate():
    games = load_json(os.path.join(OUT, "cbb_games.json"), {}) or {}
    t = [g for g in games.get("today", []) if not g["completed"]]
    for g in t:
        g["interest"] = slate_interest(g)
    t.sort(key=lambda g: -g["interest"])
    w(f"## CBB: today's slate ({D:%A %b %d}) — {len(t)} games, sorted by suggested watch score (re-rank with judgment)")
    for g in t:
        et = to_et(g["date"])
        a, h = g["away"], g["home"]
        site = " (neutral)" if g.get("neutral") else ""
        tvp = lambda x: (x.get("torvik") or {})
        extra = f" | Torvik O/D ranks: {a['name']} {tvp(a).get('oe_rank', '?')}/{tvp(a).get('de_rank', '?')}, {h['name']} {tvp(h).get('oe_rank', '?')}/{tvp(h).get('de_rank', '?')}"
        w(f"- [{g['interest']}] {fmt_time(et)} ET | {tlabel(a)} @ {tlabel(h)}{site} | TV: {'/'.join(g['tv']) or 'not listed'}"
          f"{' | ' + g['note'] if g['note'] else ''}{extra}")
    w()
    return t


def section_polls():
    polls = load_json(os.path.join(OUT, "cbb_polls.json"), []) or []
    for p in polls:
        w(f"## Poll: {p['name']} — {p.get('headline')} (released {p.get('date')})")
        for r in p["ranks"]:
            mv = "NEW" if not r.get("prev") else (f"+{r['prev'] - r['rank']}" if r["prev"] > r["rank"] else (f"-{r['rank'] - r['prev']}" if r["prev"] < r["rank"] else "="))
            w(f"{r['rank']}. {r['team']} {r['record']} (prev {r.get('prev') or 'NR'}, {mv}) {r['points']} pts" + (f", {r['fpv']} first-place" if r.get("fpv") else ""))
        w("Others receiving votes: " + "; ".join(f"{o['team']} {o['points']}" for o in p["others"]))
        w("Dropped out: " + (", ".join(p["dropped"]) or "none"))
        w()
    wk = load_json(os.path.join(OUT, "cbb_ap_week.json"))
    if wk:
        w("## AP teams: results over the past 9 days (for the Tuesday breakdown)")
        for team, gs in wk.items():
            w(f"- {team}: " + "; ".join(f"{g['date'][:10]} {g['result']} {g['us']}-{g['them']} {'vs' if g['home_away'] == 'home' else '@'} {g['opponent']}" for g in gs))
        w()


def section_torvik():
    rows = load_json(os.path.join(OUT, "raw", "torvik.json"), []) or []
    if not rows:
        w("## Torvik: unavailable today")
        return
    w(f"## Bart Torvik T-Rank {season_year(D)} (rank. team conf record | AdjO (rank) | AdjD (rank)) — top 60")
    for r in sorted(rows, key=lambda r: int(r[0]))[:60]:
        w(f"{r[0]}. {r[1]} {r[2]} {r[3]} | {r[4]:.1f} ({r[5]}) | {r[6]:.1f} ({r[7]})")
    w()
    w("## Mid-major radar: non-power-conference teams with at most 1 loss, or Torvik top 100")
    big = {"ACC", "B10", "B12", "SEC", "BE"}
    rad = [r for r in rows if r[2] not in big and (int(r[0]) <= 100 or losses(r[3]) <= 1 and wins(r[3]) >= 5)]
    for r in sorted(rad, key=lambda r: int(r[0]))[:45]:
        w(f"- T{r[0]} {r[1]} ({r[2]}) {r[3]} | O {r[5]} / D {r[7]}")
    w()


def sched_line(g):
    ha = "vs" if g["home_away"] == "home" else "@"
    if g["completed"]:
        return f"{g['date'][:10]} {g['result']} {g['us']}-{g['them']} {ha} {g['opponent']} {('(' + g['note'] + ')') if g['note'] else ''}"
    return f"{to_et(g['date']):%a %b %d %I:%M %p} ET {ha} {g['opponent']} TV:{'/'.join(x for x in g['tv'] if x) or '?'} {('(' + g['note'] + ')') if g['note'] else ''}"


def section_tracked():
    t = load_json(os.path.join(OUT, "cbb_tracked.json"), {}) or {}
    fav = t.get("favorite") or {}
    w(f"## Favorite team: {fav.get('team')} ({fav.get('record')})")
    for g in fav.get("games", []):
        w("- " + sched_line(g))
    for a in t.get("favorite_news", []):
        w(f"- NEWS {a['published'][:10]} [{a['type']}] {a['headline']} — {a.get('description') or ''} ({a['url']})")
        if a.get("story"):
            w(f"  STORY ({a['story'].get('byline') or 'ESPN'}): {a['story']['text']}")
    w()
    for team, v in (t.get("coaching_watch") or {}).items():
        w(f"## Coaching watch: {v['coach']} at {team} ({v['note']}) — {v.get('record')}")
        w("- " + " | ".join(sched_line(g) for g in v.get("games", []) if g["completed"]))
        nxt = [g for g in v.get("games", []) if not g["completed"]][:2]
        if nxt:
            w("- Next: " + " | ".join(sched_line(g) for g in nxt))
    w()


def section_news(name, items, n_story=99):
    if not items:
        w(f"## {name}: no recent items")
        return
    w(f"## {name}")
    for a in items:
        w(f"- {a['published'][:16]} [{a['type']}] {a['headline']} — {a.get('description') or ''} ({a['url']})")
        if a.get("story"):
            w(f"  STORY by {a['story'].get('byline') or 'ESPN'}: {a['story']['text']}")
    w()


def pro_sched(name, s):
    w(f"### {name} schedule (record {s.get('record')})")
    for g in s.get("last", []):
        ts = " v ".join(f"{t['abbr']} {t['score']}{'*' if t.get('winner') else ''}{' (home)' if t['home'] else ''}" for t in g["teams"])
        w(f"- {g['date'][:10]} {ts} {g['status']}")
    for g in s.get("next", []):
        w(f"- NEXT {to_et(g['date']):%a %b %d %I:%M %p} ET {g['name']} TV:{'/'.join(x for x in g['tv'] if x) or '?'}")


def section_pro():
    nhl = load_json(os.path.join(OUT, "nhl.json"))
    if nhl:
        w("## NHL — New York Islanders")
        pro_sched("Islanders", nhl["schedule"])
        for r in nhl.get("recent", []):
            w(f"RECAP: {r.get('headline')}: {r.get('recap')}")
            for v in r.get("videos", []):
                w(f"  ESPN clip: {v['title']} — {v['url']}")
        if nhl.get("standings_east"):
            w("Eastern standings (div = division place, wc = wildcard order; Metro = M, Atlantic = A):")
            for r in sorted(nhl["standings_east"], key=lambda r: (r["wc_seq"], r["div_seq"])):
                w(f"  {r['div']}{r['div_seq']} wc{r['wc_seq']} {r['team']} GP{r['gp']} {r['w']}-{r['l']}-{r['otl']} {r['pts']}pts P%{r['pct']} RW{r['rw']} GF{r['gf']} GA{r['ga']} L10 {r['l10']} {r['streak']}")
        for s in nhl.get("skaters", []):
            w(f"  skater {s['name']}: GP{s['gp']} {s['g']}G {s['a']}A {s['p']}P {s['pm']:+d} PPG{s['ppg']} TOI{s['toi_min']}")
        for g in nhl.get("goalies", []):
            w(f"  goalie {g['name']}: GP{g['gp']} {g['rec']} SV%{g['sv']} GAA{g['gaa']}")
        section_news("Islanders news", nhl.get("news"))
    nfl = load_json(os.path.join(OUT, "nfl.json"))
    if nfl:
        w("## NFL — Minnesota Vikings")
        pro_sched("Vikings", nfl["schedule"])
        for r in nfl.get("recent", []):
            w(f"RECAP: {r.get('headline')}: {r.get('recap')}")
        for g in nfl.get("standings", []):
            w(f"Standings: {g['name']}")
            for r in g["rows"]:
                w(f"  {r['abbr']} {r.get('overall') or r.get('wins', '') + '-' + r.get('losses', '')} seed {r.get('playoffSeed')} div {r.get('divisionRecord')} streak {r.get('streak')}")
        section_news("Vikings news", nfl.get("news"))
        section_news("NFL league headlines", nfl.get("league_news"))
    nba = load_json(os.path.join(OUT, "nba.json"))
    if nba:
        w("## NBA — Houston Rockets and James Harden")
        pro_sched("Rockets", nba["schedule"])
        for r in nba.get("recent", []):
            w(f"RECAP: {r.get('headline')}: {r.get('recap')}")
        for g in nba.get("standings", []):
            w(f"Standings: {g['name']}")
            for r in sorted(g["rows"], key=lambda r: int(r.get("playoffSeed") or 99)):
                w(f"  {r.get('playoffSeed')}. {r['abbr']} {r.get('wins')}-{r.get('losses')} GB {r.get('gamesBehind')} L10 {r.get('Last Ten Games')} {r.get('streak')}")
        po = nba.get("player_overview") or {}
        if po:
            st = po.get("stats") or {}
            for sp in st.get("splits", []) or []:
                w(f"Harden {sp.get('displayName')}: " + ", ".join(f"{l}={v}" for l, v in zip(st.get("labels", []), sp.get("stats", []))))
            for n in po.get("news", []):
                w(f"- Harden news {str(n.get('published'))[:10]}: {n.get('headline')} ({n.get('url')})")
        section_news("Rockets news", nba.get("news"))
    mlb = load_json(os.path.join(OUT, "mlb.json"))
    if mlb:
        section_news("MLB — Mets news", mlb.get("news"))
        section_news("MLB league headlines", mlb.get("league_news"))
    epl = load_json(os.path.join(OUT, "epl.json"))
    if epl:
        w("## Premier League — Tottenham")
        for g in epl.get("table", []):
            for r in g["rows"]:
                w(f"  {r.get('rank')}. {r['abbr']} P{r.get('gamesPlayed')} W{r.get('wins')} D{r.get('ties')} L{r.get('losses')} GD{r.get('pointDifferential')} Pts{r.get('points')}")
        for f in epl.get("fixtures", []):
            w(f"- {f['comp']} {f['date'][:16]} {f['name']} {f['status']} {' '.join(f['score'])}")
            if f.get("report"):
                w(f"  REPORT: {f['report'].get('headline')}: {f['report'].get('recap')}")
        section_news("Tottenham news", epl.get("news"))
    golf = load_json(os.path.join(OUT, "golf.json"))
    if golf:
        w("## Golf")
        for e in golf.get("events", []):
            w(f"- {e['name']} {e['date'][:10]} {e['status']}: " + "; ".join(f"{x['pos']} {x['name']} {x['score']}" for x in e["leaders"] if x.get("name")))
        section_news("Golf news", golf.get("news"))


def enrich(y, t):
    """Highlight candidates and profile links. Time-boxed; failures are fine."""
    w("## Highlight video candidates (YouTube, uploaded in the last day). Use only MATCH rows from official channels unless you verify otherwise.")
    vids = {}
    try:
        for g in y[:10]:
            q = f"{g['away']['name']} vs {g['home']['name']} highlights"
            res = media.yt_search(q, [g["away"]["name"], g["home"]["name"]])
            vids[g["id"]] = res
            w(f"### {q}")
            for v in res[:4]:
                w(f"- {v['id']} | {v['title']} | {v['channel']} ({'official' if v['official_channel'] else 'unofficial'}) | {v['age']} | {v['length']} | {'MATCH' if v['teams_in_title'] else 'no-match'}")
            time.sleep(1.0)
        for label, q, teams in (("Islanders", "Islanders highlights", ["Islanders"]), ("Rockets", "Rockets highlights", ["Rockets"]),
                                ("Vikings", "Vikings highlights", ["Vikings"]), ("Tottenham", "Tottenham highlights", ["Tottenham"])):
            res = media.yt_search(q, teams, n=3)
            w(f"### {label}")
            for v in res:
                w(f"- {v['id']} | {v['title']} | {v['channel']} | {v['age']} | {v['length']} | {'MATCH' if v['teams_in_title'] else 'no-match'}")
        ST.ok("youtube", f"{len(vids)} games searched")
    except Exception as e:
        ST.fail("youtube", e)
        w(f"(YouTube search failed: {e})")
    save_json(os.path.join(OUT, "youtube.json"), vids)
    w()

    w("## X posts embedded in today's articles (each verified through X's embed service; quote this text exactly)")
    posts = []
    for fname in ("cbb_news.json", "cbb_tracked.json", "nhl.json", "nfl.json", "nba.json", "mlb.json", "epl.json"):
        blob = load_json(os.path.join(OUT, fname))
        items = blob if isinstance(blob, list) else [a for k in ("news", "favorite_news") for a in ((blob or {}).get(k) or [])]
        for a in items:
            for u in ((a.get("story") or {}).get("embedded_posts") or []):
                if u not in [p[0] for p in posts]:
                    posts.append((u, a.get("headline")))
    shown = 0
    for u, src in posts[:24]:
        try:
            r = media.x_check(u)
            w(f"- {r['author']} — \"{r['text']}\" — {r['byline']} — {r['url']} (embedded in: {src})")
            shown += 1
        except Exception:
            pass
    if not shown:
        w("(none found today; use media.py xfind on articles you read)")
    ST.ok("x_posts", f"{shown} verified of {len(posts)} found")
    w()

    w("## Verified profile links (Sports Reference first, ESPN fallback). Only link names listed here or printed by links.py.")
    want = []
    summ = load_json(os.path.join(OUT, "cbb_summaries.json"), {}) or {}
    for g in y[:16]:
        s = summ.get(g["id"]) or {}
        full = g["away"]["id"] == FAV or g["home"]["id"] == FAV
        for team in s.get("box", []):
            ps = sorted(team["players"], key=lambda r: -int(r["stats"].get("PTS", "0") or 0))
            for p in ps[: (9 if full else 2)]:
                want.append((p["name"], team["team"], p["id"]))
    start = time.time()
    found = 0
    seen = set()
    # Coaches first: favorite team, coaching watch, then both teams in the top games and tonight's top slate.
    for wt in CFG["cbb"]["coaching_watch"]:
        u = links.resolve(wt["coach"], kind="coach", allow_network=True)
        if u:
            w(f"- COACH {wt['coach']} ({wt['team']}): {u}")
    schools = [CFG["cbb"]["favorite_team"]["name"]]
    for g in y[:10] + t[:10]:
        for side in ("away", "home"):
            nm = g[side]["name"]
            if g[side].get("conf_id") and nm not in schools:
                schools.append(nm)
    for sc in schools:
        if time.time() - start > LINK_BUDGET_S * 0.6 and sc != schools[0]:
            c = None
            cache = links.load_json(links.CACHE, {}) or {}
            hit = cache.get(f"school|{sc.lower()}|{season_year(D)}")
            if hit:
                c = tuple(hit)
        else:
            c = links.school_coach(sc, season_year(D))
        if c:
            w(f"- COACH {c[0]} ({sc}): {c[1]}")
    for name, school, pid in want:
        if name in seen:
            continue
        seen.add(name)
        net = time.time() - start < LINK_BUDGET_S
        u = links.best(name, school, pid, allow_network=net)
        if u:
            found += 1
            w(f"- {name} ({school}): {u}")
    ST.ok("links", f"{found} players linked")
    w()


if __name__ == "__main__":
    w(f"# FACTS for {CFG['edition_name']} — {D:%A, %B %d, %Y} (all times ET)")
    st = load_json(os.path.join(OUT, "status.json"), {}) or {}
    w("Collection status: " + "; ".join(f"{k}={'ok' if v['ok'] else 'FAILED (' + v['detail'] + ')'}" for k, v in st.items()))
    w(f"Day of week: {D:%A}. {'TUESDAY: include the full AP Top 25 breakdown.' if D.weekday() == 1 else ''}")
    w()
    y, t = [], []
    for fn in (section_cbb, section_slate, section_polls, section_torvik, section_tracked):
        try:
            r = fn()
            if fn is section_cbb:
                y = r
            if fn is section_slate:
                t = r
        except Exception as e:
            w(f"(section {fn.__name__} failed: {e})")
    try:
        section_news("CBB national news (non-recap first)", load_json(os.path.join(OUT, "cbb_news.json"), []))
    except Exception as e:
        w(f"(cbb news failed: {e})")
    try:
        section_pro()
    except Exception as e:
        w(f"(pro section failed: {e})")
    if os.environ.get("SKIP_ENRICH") != "1":
        try:
            enrich(y, t)
        except Exception as e:
            w(f"(enrich failed: {e})")
    path = os.path.join(OUT, "facts.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(str(x) for x in lines))
    save_json(os.path.join(OUT, "slate_ranked.json"), [{"id": g["id"], "interest": g["interest"]} for g in t])
    print(f"[digest] wrote {path} ({len(lines)} lines)")
