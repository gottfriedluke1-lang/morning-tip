# RUNBOOK — what the scheduled cloud run does

You are producing today's edition of **The Morning Tip**, a personal sports briefing for one reader. Follow these steps in order. Every shell command runs from the repository root. `DATE` means today's New York date (`TZ=America/New_York date +%F`).

The prime directive: **something accurate always gets published and the reader always gets a push.** Never fabricate anything. Optional pieces never block delivery.

## 0. Setup
```bash
git config user.name "Morning Tip Bot"; git config user.email "morning-tip-bot@users.noreply.github.com"
git pull --rebase --quiet || true
python3 --version
```

## 1. Guard
`python3 pipeline/guard.py`
- Exit code 10 → reply with its one-line reason and **stop**. Do nothing else (no commits, no push).
- If it prints `LAST_CHANCE`, remember that for step 9.

## 2. Collect and digest (no AI, about 5 minutes)
```bash
python3 pipeline/collect.py
python3 pipeline/digest.py
```
If either crashes outright, run it once more. Then continue no matter what: `status.json` records gaps.

**If `cbb_scoreboards` failed** (the core data is missing, for example a network block shows as "403 … agent proxy"):
- Skip step 3. Never replace a good page with an empty backup.
- Build the edition from research alone in steps 5-6 instead: WebSearch/WebFetch for last night's scores, Villanova, today's slate and the pro teams. Say clearly in `run_notes.txt` that the structured data was unavailable.
- Still publish and notify. A thinner edition beats no edition.

## 3. Publish the backup edition immediately
```bash
python3 pipeline/backup.py && python3 pipeline/render.py --backup
git add -A && git commit -qm "Backup edition DATE" && git push -q
```
If the push is rejected, `git pull --rebase` and push again. After this step the site has a real edition for today.

## 4. Read the brief
Read `EDITORIAL.md` (the reader's requirements), `FEEDBACK.md` (newer rules, which win), `COMPONENTS.md` (HTML blocks), and all of `data/DATE/facts.md`. Skim `examples/2026-12-02-body.html` for the expected depth and voice.

## 5. Research (about 20 minutes; stop at 7:35 AM New York time)
facts.md covers scores, box scores, recaps, polls, Torvik, schedules, standings and ESPN news. Go beyond it:
- **College basketball:** use WebSearch/WebFetch on CBS Sports, The Athletic headlines, school and conference sites, beat writers, and specialist outlets (The Field of 68, Stadium, Rothstein's 247 column, KenPom/Torvik write-ups). Look for coaching news, transfers, recruiting, and interesting mid-majors. On Tuesdays, build the AP Top 25 breakdown.
- **Social:** search X content, e.g. `site:x.com JonRothstein`, `site:x.com GoodmanHoops`, `site:x.com ryanhammer09`, plus memes and fan reactions to last night's games. Verify **every** post with `python3 pipeline/media.py x <url>` and quote the exact text it returns. Unverifiable means it's left out.
- **Links:** for each player or coach you name, use facts.md's link list or run `python3 pipeline/links.py "Name" "School"`, `--coach "Name"`, or `--school "School"`. NOT_FOUND means no link: write the name as plain text.
- **Video:** use the candidates in facts.md (MATCH + official channel) or `python3 pipeline/media.py yt "Team A vs Team B highlights" --teams "Team A" "Team B"`. Confirm with `media.py ytcheck ID`.
- **Pros:** fill gaps for the Mets, Vikings, Islanders, Rockets/Harden, Tottenham and golf from credible current sources.

## 6. Write
- `data/DATE/body.html`: the full edition in COMPONENTS.md markup. Digest first, college basketball, pros, then the viewing guide, then feedback and sources.
- `data/DATE/push.txt`: 2-4 short plain-text lines for the phone notification (the lead story, a Villanova line when relevant, tonight's best game). No HTML.
- `data/DATE/run_notes.txt`: one or two plain sentences on anything skipped or unverifiable today, for the page footer. Leave it empty if nothing was skipped.

**Deadline:** if New York time reaches **7:45 AM** (on a LAST_CHANCE run, 30 minutes after it started) before you finish, stop writing. Close the sections you have, make sure the viewing guide is included, and go to step 7.

## 7. Check
`python3 pipeline/check.py`. Fix every problem by correcting or removing the item, then run it again. At most three passes; after that, delete whatever is still flagged.

## 8. Publish the full edition
```bash
python3 pipeline/profiles.py   # quick-look cards for linked names (optional; skip if it errors)
python3 pipeline/render.py
touch data/DATE/DONE
git add -A && git commit -qm "Edition DATE" && git push -q
```
Same rejected-push handling as step 3.

## 9. Notify
Wait about 60 seconds for GitHub Pages to deploy, then:
```bash
sleep 60; python3 pipeline/notify.py
```
`NTFY_TOPIC` is given in the scheduled task's own prompt; export it first.
If `notify.py` fails, send the same text plus the edition link with your PushNotification tool, so the reader still hears about it.

**If steps 4-8 failed:** on a normal run, don't notify (the next hourly run retries). On a LAST_CHANCE run, run `python3 pipeline/notify.py --backup`, then `touch data/DATE/DONE` and commit and push, so the reader still gets the backup edition.

## 10. Report
Finish with a short summary: guard result, failed data sources, sections written, items dropped by check.py, push sent or not. This summary is the run history the reader and Claude use to diagnose problems.
