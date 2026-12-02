#!/usr/bin/env python3
"""Wrap an edition body in the site template and publish it into docs/ (GitHub Pages).

  python3 pipeline/render.py            -> uses data/<date>/body.html (the full edition)
  python3 pipeline/render.py --backup   -> uses data/<date>/body_backup.html

Writes docs/editions/<date>.html, docs/index.html (latest), docs/archive.html and docs/style.css.
"""
import datetime
import glob
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import NY, ROOT, edition_date, load_json

d = edition_date()
day = os.path.join(ROOT, "data", d.isoformat())
backup = "--backup" in sys.argv
body_path = os.path.join(day, "body_backup.html" if backup else "body.html")
with open(body_path, encoding="utf-8") as f:
    body = f.read()
with open(os.path.join(ROOT, "site_template", "page.html"), encoding="utf-8") as f:
    page = f.read()

docs = os.path.join(ROOT, "docs")
os.makedirs(os.path.join(docs, "editions"), exist_ok=True)
shutil.copy(os.path.join(ROOT, "site_template", "style.css"), os.path.join(docs, "style.css"))
shutil.copy(os.path.join(ROOT, "site_template", "peek.js"), os.path.join(docs, "peek.js"))
import json
profiles = {} if backup else (load_json(os.path.join(day, "profiles.json"), {}) or {})
profiles_json = json.dumps(profiles, ensure_ascii=False).replace("</", "<\\/")
open(os.path.join(docs, ".nojekyll"), "w").close()

status = load_json(os.path.join(day, "status.json"), {}) or {}
failed = [k for k, v in status.items() if not v.get("ok")]
notes = ""
try:
    with open(os.path.join(day, "run_notes.txt"), encoding="utf-8") as f:
        notes = f.read().strip()
except FileNotFoundError:
    pass
built = datetime.datetime.now(NY)
status_note = (f"Built {built:%a %b %d, %I:%M %p %Z}. "
               + ("Automatic backup edition: the full write-up did not finish this morning. " if backup else "")
               + (f"Data sources that failed today: {', '.join(failed)}. " if failed else "All data sources responded. ")
               + (notes if notes else ""))
existing = sorted(glob.glob(os.path.join(docs, "editions", "*.html")))
n = len([p for p in existing if os.path.basename(p) != f"{d.isoformat()}.html"]) + 1


def fill(root):
    return (page.replace("{{TITLE}}", f"The Morning Tip · {d:%b} {d.day}, {d.year}")
                .replace("{{DATE_LONG}}", f"{d:%A, %B} {d.day}, {d.year}")
                .replace("{{DATA_NOTE}}", "Data through last night")
                .replace("{{EDITION_LABEL}}", f"Edition {n}" + (" · backup" if backup else ""))
                .replace("{{STATUS_NOTE}}", status_note.replace("<", "&lt;"))
                .replace("{{ROOT}}", root)
                .replace("{{PROFILES}}", profiles_json)
                .replace("{{BODY}}", body))


with open(os.path.join(docs, "editions", f"{d.isoformat()}.html"), "w", encoding="utf-8") as f:
    f.write(fill("../"))
with open(os.path.join(docs, "index.html"), "w", encoding="utf-8") as f:
    f.write(fill(""))

items = sorted(glob.glob(os.path.join(docs, "editions", "*.html")), reverse=True)
lis = "\n".join(
    f'    <li><a href="editions/{os.path.basename(p)}">{datetime.date.fromisoformat(os.path.basename(p)[:10]):%a %b %d, %Y}</a></li>'
    for p in items)
arch = (page.replace("{{TITLE}}", "The Morning Tip · Archive").replace("{{DATE_LONG}}", "Archive")
        .replace("{{DATA_NOTE}}", f"{len(items)} editions").replace("{{EDITION_LABEL}}", "")
        .replace("{{STATUS_NOTE}}", "").replace("{{ROOT}}", "").replace("{{PROFILES}}", "{}")
        .replace("{{BODY}}", f'<div class="wrap">\n  <h2>Every edition</h2>\n  <ul class="archive">\n{lis}\n  </ul>\n</div>'))
with open(os.path.join(docs, "archive.html"), "w", encoding="utf-8") as f:
    f.write(arch)
print(f"render: published {'backup' if backup else 'full'} edition {n} for {d}")
