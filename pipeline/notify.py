#!/usr/bin/env python3
"""Send the phone push through ntfy (https://ntfy.sh). Free, no account needed.

  NTFY_TOPIC=your-secret-topic python3 pipeline/notify.py [--backup] [--test]

Message text comes from data/<date>/push.txt (2-4 short lines written by the writer step).
Tapping the notification opens today's edition on the website.
"""
import datetime
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, edition_date, load_config

cfg = load_config()
topic = os.environ.get("NTFY_TOPIC") or ""
for i, a in enumerate(sys.argv):
    if a == "--topic" and i + 1 < len(sys.argv):
        topic = sys.argv[i + 1]
if not topic:
    print("notify: no NTFY_TOPIC set; nothing sent")
    sys.exit(2)

d = edition_date()
site = cfg.get("site_url", "").rstrip("/")
url = f"{site}/editions/{d.isoformat()}.html" if site.startswith("http") else ""
if "--test" in sys.argv:
    title, body = "The Morning Tip: test", "If you can read this, phone delivery works. Tap to open the latest edition."
    url = f"{site}/" if site.startswith("http") else ""
else:
    p = os.path.join(ROOT, "data", d.isoformat(), "push.txt")
    try:
        with open(p, encoding="utf-8") as f:
            body = f.read().strip()[:900]
    except FileNotFoundError:
        body = "Today's edition is ready."
    title = f"The Morning Tip · {d:%a %b} {d.day}"
    if "--backup" in sys.argv:
        title += " (backup edition)"

import base64


def header_text(s):
    """HTTP headers must be ASCII; ntfy decodes RFC 2047 for anything else."""
    try:
        s.encode("ascii")
        return s
    except UnicodeEncodeError:
        return "=?UTF-8?B?" + base64.b64encode(s.encode("utf-8")).decode() + "?="


headers = {"Title": header_text(title), "Tags": "basketball", "Priority": "default"}
if url:
    headers["Click"] = url
    headers["Actions"] = f"view, Open edition, {url}"
req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=body.encode("utf-8"), method="POST", headers=headers)
for attempt in range(3):
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            print(f"notify: sent ({r.status}) at {datetime.datetime.now():%H:%M:%S}")
            sys.exit(0)
    except Exception as e:
        print(f"notify: attempt {attempt + 1} failed: {e}")
sys.exit(1)
