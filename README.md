# The Morning Tip

A personal daily sports briefing, built automatically every morning and delivered as a phone push that opens the edition on this repository's GitHub Pages site.

## How a run works
A Claude cloud scheduled task fires at 10:45, 11:45 and 12:45 UTC. `pipeline/guard.py` lets the 6:45 AM New York run do the work; later runs are retries that skip once the edition exists. Each run follows [RUNBOOK.md](RUNBOOK.md):

1. **Collect** (`pipeline/collect.py`, no AI): ESPN scoreboards for every Division I game, box scores, recaps, polls, schedules, standings and news; Bart Torvik ratings; the NHL's official API. Each source is independent, and failures are recorded in `data/<date>/status.json`.
2. **Digest** (`pipeline/digest.py`): condenses everything into `data/<date>/facts.md`, ranks last night's games and tonight's slate, finds YouTube highlight candidates, and resolves Sports Reference profile links (cached in `links/`).
3. **Backup**: a data-only edition is published right away, so the site always has today's edition.
4. **Write**: Claude researches beyond the data, following [EDITORIAL.md](EDITORIAL.md) and [FEEDBACK.md](FEEDBACK.md).
5. **Check** (`pipeline/check.py`): verifies every link, video and X post before publishing.
6. **Publish and notify**: `pipeline/render.py` writes `docs/`, and `pipeline/notify.py` sends the ntfy push.

## Where to look when something goes wrong
- The scheduled task's run list at claude.ai/code shows every run's full transcript and closing summary.
- `data/<date>/status.json`: which data sources failed.
- `data/<date>/run_notes.txt`: what the writer skipped.
- Commit history: "Backup edition" without a later "Edition" commit means the write-up didn't finish that day.

## Changing what's covered
Edit `FEEDBACK.md` (dated rules, newest first) or `config.json` (teams and accounts). Every run reads them fresh.
