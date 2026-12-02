#!/usr/bin/env python3
"""Decide whether this scheduled run should produce today's edition.

The cloud schedule fires at 10:45, 11:45 and 12:45 UTC. In New York that is
  winter (EST): 5:45 (skipped, too early), 6:45 (main run), 7:45 (retry)
  summer (EDT): 6:45 (main run), 7:45 (retry), 8:45 (late retry)
so the main run always starts at 6:45 AM local and the edition arrives before 8:00 AM.

Exit 0  -> go: today's edition isn't finished and it's 6:30 AM or later in New York.
Exit 10 -> skip: too early, or today's edition is already finished (data/<date>/DONE exists).
FORCE=1 overrides both checks for manual runs.
Prints LAST_CHANCE at 7:30 AM or later: that run must notify even if only the backup edition exists.
"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import NY, ROOT, edition_date

now = datetime.datetime.now(NY)
d = edition_date()
done = os.path.exists(os.path.join(ROOT, "data", d.isoformat(), "DONE"))
if os.environ.get("FORCE") == "1":
    print(f"GO (forced) {now:%Y-%m-%d %H:%M %Z}")
    sys.exit(0)
if done:
    print(f"SKIP: edition for {d} already finished")
    sys.exit(10)
if (now.hour, now.minute) < (6, 30):
    print(f"SKIP: {now:%H:%M %Z} is before 6:30 AM in New York (the unused winter slot)")
    sys.exit(10)
print(f"GO {now:%Y-%m-%d %H:%M %Z}" + (" LAST_CHANCE" if (now.hour, now.minute) >= (7, 30) else ""))
sys.exit(0)
