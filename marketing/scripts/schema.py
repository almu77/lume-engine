"""Shared column definitions for the Lume script engine.

One place to change the shape of a script record. Everything else imports from here.
Ported from the Tough Hair v2 engine (toughhair-marketing-v2/scripts/schema.py) on 2026-10-14.
Differences: every row also carries a `mission` (which Lume wake-up mission the video shows)
and a `target_niche` (which audience it is aimed at). Both are what the mission-by-mission
validation reads back, so they are first-class fields, not notes.
"""

# The five editable copy fields, in render/log order. Must match FIELDS in script-console.html.
COPY_FIELDS = ["hook", "script", "app_demo", "cta", "description"]

# script-log.csv - the permanent record. Append-only; never rewritten in place.
LOG_COLUMNS = (
    ["row_id", "batch_date", "account", "video_tag",
     "angle_no", "angle", "format", "mission", "target_niche", "test",
     "timing_target", "rationale"]
    + [f"{p}_{f}" for f in COPY_FIELDS for p in ("proposed", "final")]
    + [f"{f}_edited" for f in COPY_FIELDS]
    + ["action", "edit_reason", "reason", "status", "synced_at", "notes"]
)

# lume-video-data-inbox.csv -> Apps Script -> "Lume - Video Data" sheet, tab "Video Data".
# Left side = inbox csv header, right side = sheet header it maps to.
# Live headers read from the sheet 2026-10-14: # | Video Tag | Format | Angle | Date Published |
# Script | Description. Mission / Target Niche / Posted to which account do NOT exist yet - the
# Apps Script skips any column it can't find (and logs it), so these are written the moment
# the columns are added (run addMissingColumns() once in the Apps Script editor).
INBOX_TO_SHEET = {
    "video_tag":         "Video Tag",
    "format":            "Format",
    "angle":             "Angle",
    "script":            "Script",          # hook + body + app demo + CTA, newline separated
    "description":       "Description",
    "mission":           "Mission",
    "target_niche":      "Target Niche",
    "posted_to_account": "Posted to which account",
}
INBOX_COLUMNS = list(INBOX_TO_SHEET.keys())

# Drive filenames. These MUST differ from the Tough Hair ones (video-data-inbox.csv,
# tag-index.csv, sheet-schema.csv): the Tough Hair Apps Script is still installed and polls
# Drive every minute for `video-data-inbox.csv` - a Lume inbox under that name would be
# inserted into the Tough Hair sheet.
INBOX_FILE = "lume-video-data-inbox.csv"
TAG_INDEX_FILE = "lume-tag-index.csv"
SCHEMA_FILE = "lume-sheet-schema.csv"

STATUSES = ["draft", "approved", "rewrite", "killed", "synced"]

# Test labels (Alp, 2026-12-17). Every script from batch 2026-12-18 carries exactly one; it is
# printed as the first line of the sheet's Script cell, above [HOOK], e.g. "[Native Captions]".
# One label = one changed variable; a test video changes nothing else (no double tests).
#   Third-person Frame    - only the opening shot changes (third-person / tripod first frame)
#   Native Captions       - only the caption style changes (TikTok-native text, not the Snapchat bar)
#   Third-person Caption  - only the hook wording changes ("my gf set my alarm so I have to ...")
#   Control               - the mission's current default, unchanged
# How many of each a day, and on which missions, is DATA: tests.csv in the console database.
TEST_LABELS = ["Third-person Frame", "Native Captions", "Third-person Caption", "Control"]
CONTROL_LABEL = "Control"
# Rows logged before the test field existed have it blank; they render with no label line.
TEST_FROM_BATCH = "2026-12-18"
