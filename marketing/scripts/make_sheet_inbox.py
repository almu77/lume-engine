#!/usr/bin/env python3
"""Write lume-video-data-inbox.csv for the bound Apps Script to insert into "Lume - Video Data".

One row per APPROVED script in the batch. Claude then uploads it to Drive (connector
create_file) with the exact name `lume-video-data-inbox.csv`.

  *** NEVER name it video-data-inbox.csv - that is the Tough Hair inbox, and the Tough Hair
      Apps Script (still installed) would insert these rows into the Tough Hair sheet. ***

  *** BEFORE UPLOADING: re-read lume-tag-index.csv and pass --verify-tags. ***

A tag shown on a draft is PROVISIONAL (Alp, 2026-12-24: always the next number in line, no
skips). The real tag is given here: each account's approved rows are renumbered to live max + 1,
+ 2, ... so batches that were never reviewed, killed scripts and reposts added from the Repost
maker page leave no gap and cause no collision. The new tags are written to script-log.csv,
review.json and shoot-sheet.md; row_id never changes. Rows of this batch still waiting for a
rewrite are renumbered to follow on.

Rows are marked "sent to sheet as <tag>". If a sent row is still unsynced and the live max has
reached its tag, it is probably in the sheet already: this STOPS instead of adding it twice.

Usage:
  python3 scripts/make_sheet_inbox.py <batch_date> --verify-tags realtimejake=0,realjakemu=4
  add --resend only after checking that the sent rows are NOT in the sheet
"""
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schema import INBOX_COLUMNS, INBOX_FILE  # noqa: E402
from log_io import read_log, write_log  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, INBOX_FILE)
TAG_RE = re.compile(r"^([a-z][a-z0-9_.]*?)(\d+)$")


def parse_tag(tag):
    m = TAG_RE.match((tag or "").strip())
    return (m.group(1), int(m.group(2))) if m else (None, None)


def build_script_cell(r):
    """Hook + body + app demo + CTA collapse into the one Script cell, newline separated,
    each part [TAG]-prefixed so the cell is scannable on a shoot day and can be split back
    into columns programmatically later."""
    parts = []
    test = (r.get("test") or "").strip()
    if test:
        parts.append(f"[{test}]")   # the test label sits above [HOOK] (Alp, 2026-12-17)
    hook = r.get("final_hook") or r.get("proposed_hook", "")
    if hook:
        parts.append("[HOOK] " + hook.strip())
    body = r.get("final_script") or r.get("proposed_script", "")
    # the script's own first "[caption] ..." line repeats the hook: drop it, [HOOK] already carries it
    lines = body.strip().split("\n")
    if hook and lines and lines[0].strip().lower().startswith("[caption]") and \
            lines[0].split("]", 1)[1].strip() == hook.strip():
        body = "\n".join(lines[1:])
    if body:
        parts.append(body.strip())
    demo = r.get("final_app_demo") or r.get("proposed_app_demo", "")
    if demo:
        parts.append("[APP] " + demo.strip())
    cta = r.get("final_cta") or r.get("proposed_cta", "")
    if cta and cta.strip().lower() != "none":
        parts.append("[CTA] " + cta.strip())
    return "\n".join(parts)


SENT_RE = re.compile(r"sent to sheet as (\S+)")


def renumber(rows, live_max):
    """Give this batch's unsynced rows the next numbers in line. Approved rows come first, then
    the ones still in draft/rewrite. Returns {row_id: (old_tag, new_tag)} for changed rows."""
    changed = {}
    for acct, top in live_max.items():
        mine = [r for r in rows if r.get("account", "").strip() == acct]
        mine.sort(key=lambda r: (r["status"] != "approved", parse_tag(r["video_tag"])[1] or 0))
        for i, r in enumerate(mine, 1):
            new = f"{acct}{top + i}"
            if r["video_tag"] != new:
                changed[r["row_id"]] = (r["video_tag"], new)
                r["video_tag"] = new
    return changed


def update_console_files(changed):
    """Carry the new tags into what Alp sees: the review cards and the shoot sheet."""
    p = os.path.join(ROOT, "review.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as fh:
            rv = json.load(fh)
        for r in rv.get("rows", []):
            if r.get("row_id") in changed:
                r["video_tag"] = changed[r["row_id"]][1]
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(rv, fh, ensure_ascii=False, indent=1)
    p = os.path.join(ROOT, "shoot-sheet.md")
    if os.path.exists(p):
        new = dict(changed.values())
        with open(p, encoding="utf-8") as fh:
            txt = fh.read()
        # one pass, so 202 -> 203 and 203 -> 204 can't chain; whole tags only, lume_ prefix allowed
        pat = re.compile("(?<![a-z0-9])(" + "|".join(map(re.escape, new)) + r")(?!\d)")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(pat.sub(lambda m: new[m.group(1)], txt))


def main():
    if len(sys.argv) < 2:
        print("usage: make_sheet_inbox.py <batch_date> [--verify-tags acct=max,acct=max]")
        return 1
    batch = sys.argv[1]
    live_max = {}
    if "--verify-tags" in sys.argv:
        for part in sys.argv[sys.argv.index("--verify-tags") + 1].split(","):
            acct, _, val = part.partition("=")
            live_max[acct.strip()] = int(val or 0)

    log = read_log()
    batch_rows = [r for r in log if r.get("batch_date") == batch]
    rows = [r for r in batch_rows if r.get("status") == "approved"]
    if not rows:
        print(f"FAIL: no approved rows for batch {batch}.")
        return 1

    for r in rows:
        if parse_tag(r.get("video_tag"))[0] is None:
            print(f"FAIL: unparseable tag {r.get('video_tag')!r} on row {r['row_id']}")
            return 1

    if live_max:
        missing = sorted({r["account"].strip() for r in rows} - set(live_max))
        if missing:
            print(f"STOP - no live max given for {', '.join(missing)}. Read lume-tag-index.csv and "
                  "pass every account (use 0 only for an account with no rows in the sheet).")
            return 2
        landed = []
        for r in rows:
            sent = SENT_RE.findall(r.get("notes") or "")
            acct, num = parse_tag(sent[-1]) if sent else (None, None)
            if acct and num <= live_max.get(acct, 0):
                landed.append((r["row_id"], sent[-1]))
        if landed and "--resend" not in sys.argv:
            print("STOP - these rows were already sent and the sheet has reached their tags:")
            for rid, tag in landed:
                print(f"  {rid}: {tag}")
            print("Look them up in the sheet. There: run mark_synced.py. Not there: re-run with --resend.")
            return 2
        changed = renumber([r for r in batch_rows if r.get("status") in ("approved", "draft", "rewrite")],
                           live_max)
        for r in rows:
            note = SENT_RE.sub("", r.get("notes") or "").strip(" |")
            r["notes"] = (note + " | " if note else "") + f"sent to sheet as {r['video_tag']}"
        write_log(log)
        if changed:
            update_console_files(changed)
            print(f"renumbered {len(changed)} row(s) to the next tags in line:")
            for rid, (old, new) in changed.items():
                print(f"  {rid}: {old} -> {new}")
    if not live_max:
        print("WARNING: ran without --verify-tags, so the tags are still provisional. Do NOT upload. "
              "Re-read lume-tag-index.csv and re-run with it.")

    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=INBOX_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({
                "video_tag": r.get("video_tag", ""),
                "format": r.get("format", ""),
                "angle": r.get("angle", ""),
                "script": build_script_cell(r),
                "description": r.get("final_description") or r.get("proposed_description", ""),
                "mission": r.get("mission", ""),
                "target_niche": r.get("target_niche", ""),
                "posted_to_account": r.get("account", ""),
            })
    print(f"wrote {OUT} - {len(rows)} rows for batch {batch}")
    print(f"Next: upload to Drive via create_file, exact title '{INBOX_FILE}', "
          "contentMimeType text/csv, disableConversionToGoogleType true.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
