#!/usr/bin/env python3
"""Build data/<date>/body_backup.html and push.txt straight from collected data (no AI).

This is the safety net: it is rendered and published before the writer starts, so the site always
has a real edition for the day, even if everything after collection fails.
"""
import html
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import digest  # reuses the interest scoring; importing does not run digest's main block
from common import edition_date, fmt_time, load_json, to_et

D = edition_date()
day = digest.OUT
e = html.escape


def t(team):
    r = f"#{team['rank']} " if team.get("rank") else ""
    return f"{r}{e(team['name'])}"


games = load_json(os.path.join(day, "cbb_games.json"), {}) or {}
y = [g for g in games.get("yesterday", []) if g["completed"]]
for g in y:
    g["interest"], g["margin"] = digest.final_interest(g)
y.sort(key=lambda g: -g["interest"])
s = [g for g in games.get("today", []) if not g["completed"]]
for g in s:
    g["interest"] = digest.slate_interest(g)
s.sort(key=lambda g: -g["interest"])

parts = ['  <div class="callout"><h4>Backup edition</h4><p style="margin:0">This version is built automatically from the '
         'morning data. If the full write-up finishes, it replaces this page.</p></div>']
parts.append('  <h2><span class="tag">College basketball</span>Last night\'s most interesting results</h2>')
parts.append('  <div class="tbl"><table><thead><tr><th>Result</th><th>Top scorers</th><th>Note</th></tr></thead><tbody>')
for g in y[:25]:
    a, h = g["away"], g["home"]
    lead = lambda x: (f"{e(x['leaders']['points']['name'])} {e(str(x['leaders']['points']['value']))}" if x["leaders"].get("points") else "")
    parts.append(f"    <tr><td>{t(a)} {e(str(a['score']))}, {t(h)} {e(str(h['score']))} ({e(g['status'])})</td>"
                 f"<td>{lead(a)}; {lead(h)}</td><td>{e(g['note'])}</td></tr>")
parts.append("  </tbody></table></div>")

tr = load_json(os.path.join(day, "cbb_tracked.json"), {}) or {}
fav = tr.get("favorite") or {}
if fav:
    done = [g for g in fav.get("games", []) if g["completed"]]
    nxt = [g for g in fav.get("games", []) if not g["completed"]][:2]
    parts.append(f'  <h2><span class="tag">Your team</span>{e(fav.get("team") or "")} ({e(fav.get("record") or "")})</h2><ul>')
    for g in done[-3:]:
        parts.append(f"    <li>{e(g['date'][:10])}: {g['result']} {e(str(g['us']))}-{e(str(g['them']))} "
                     f"{'vs' if g['home_away'] == 'home' else 'at'} {e(g['opponent'])}</li>")
    for g in nxt:
        parts.append(f"    <li>Next: {to_et(g['date']):%a %b %d, %I:%M %p} ET "
                     f"{'vs' if g['home_away'] == 'home' else 'at'} {e(g['opponent'])}</li>")
    parts.append("  </ul>")


def pro_line(name, path, sport_label):
    j = load_json(os.path.join(day, path))
    if not j:
        return
    sch = j.get("schedule") or {}
    parts.append(f'  <h3>{e(name)} ({e(sch.get("record") or "")})</h3><ul>')
    for g in (sch.get("last") or [])[-2:]:
        line = " v ".join(f"{e(x['abbr'])} {e(str(x['score']))}" for x in g["teams"])
        parts.append(f"    <li>{e(g['date'][:10])}: {line} ({e(g['status'])})</li>")
    for g in (sch.get("next") or [])[:1]:
        parts.append(f"    <li>Next: {to_et(g['date']):%a %b %d, %I:%M %p} ET, {e(g['name'])}</li>")
    for a in (j.get("news") or [])[:3]:
        parts.append(f'    <li><a href="{e(a["url"] or "#")}">{e(a["headline"] or "")}</a></li>')
    parts.append("  </ul>")


parts.append('  <h2><span class="tag">Pros</span>Your teams</h2>')
pro_line("Vikings", "nfl.json", "NFL")
pro_line("Islanders", "nhl.json", "NHL")
pro_line("Rockets", "nba.json", "NBA")
mlb = load_json(os.path.join(day, "mlb.json")) or {}
if mlb.get("news"):
    parts.append("  <h3>Mets</h3><ul>" + "".join(f'<li><a href="{e(a["url"] or "#")}">{e(a["headline"] or "")}</a></li>' for a in mlb["news"][:4]) + "</ul>")
epl = load_json(os.path.join(day, "epl.json")) or {}
if epl:
    parts.append("  <h3>Tottenham</h3><ul>" + "".join(f"<li>{e(f['date'][:10])}: {e(f['name'])} ({e(f['status'])}) {e(' '.join(f['score']))}</li>" for f in epl.get("fixtures", [])[-3:]) + "</ul>")

parts.append('  <h2><span class="tag">Tonight · all times ET</span>What to watch</h2>')
parts.append('  <div class="tbl"><table><thead><tr><th>#</th><th>Matchup</th><th>Tip</th><th>TV</th></tr></thead><tbody>')
for i, g in enumerate(s[:15], 1):
    parts.append(f'    <tr><td class="rank">{i}</td><td>{t(g["away"])} ({e(g["away"]["record"])}) at {t(g["home"])} ({e(g["home"]["record"])})</td>'
                 f'<td class="num">{fmt_time(to_et(g["date"]))}</td><td>{e("/".join(g["tv"]) or "not listed")}</td></tr>')
parts.append("  </tbody></table></div>")
parts.append('  <h2><span class="tag">Your turn</span>Feedback</h2><p>Tell me what to change; feedback goes into FEEDBACK.md and shapes every later edition.</p>')
parts.append("</div>")

with open(os.path.join(day, "body_backup.html"), "w", encoding="utf-8") as f:
    f.write("\n".join(parts))
push = os.path.join(day, "push.txt")
if not os.path.exists(push):
    top = y[0] if y else None
    msg = []
    if top:
        msg.append(f"{top['away']['name']} {top['away']['score']}, {top['home']['name']} {top['home']['score']}")
    if s:
        msg.append(f"Tonight: {s[0]['away']['name']} at {s[0]['home']['name']}, {fmt_time(to_et(s[0]['date']))}")
    with open(push, "w", encoding="utf-8") as f:
        f.write("\n".join(msg) or "Today's edition is ready.")
print("backup: body_backup.html written")
