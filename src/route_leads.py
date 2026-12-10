#!/usr/bin/env python3
"""Lead routing - rule engine for the SWYNEX 'Map workflow' practice task.

Reads lead events (CSV or JSON), validates every record, and assigns each one a
routing state and an owner according to docs/workflow-map.md.
Standard library only (Python 3.8+). All data is synthetic.

Exit codes: 0 = ran OK | 1 = file-level error (missing file / missing columns /
unreadable) | 2 = input contained zero records (header-only / empty list).
"""
import argparse, csv, json, re, sys
from collections import Counter

FIELDS = ["event_id", "lead_id", "segment", "status", "attempt"]
OUT_FIELDS = FIELDS + ["validation_result", "route_state", "owner", "rule_id", "reason"]

SEGMENT_TEAM = {            # owner rules: segment -> owning team (assumption A4)
    "Enterprise": "Enterprise Sales Team",
    "Mid-market": "Mid-Market Sales Team",
    "Small business": "SMB Sales Team",
}
SEGMENT_LEAD = {            # escalation owner per segment
    "Enterprise": "Enterprise Team Lead",
    "Mid-market": "Mid-Market Team Lead",
    "Small business": "SMB Team Lead",
}
VALID_STATUS = ("open", "pending", "closed")
MAX_ATTEMPT = 3             # assumption A3
EXCEPTION_OWNER = "Data Steward (Exception Queue)"
ARCHIVE_OWNER = "No owner (archived)"
RE_EVENT = re.compile(r"^EVENT-\d{4}$")
RE_LEAD = re.compile(r"^LEAD-\d{4}$")


class FileLevelError(Exception):
    pass


def load_records(path):
    """Return list of dicts with every field as text. Missing -> '' (never invented)."""
    try:
        if path.lower().endswith(".json"):
            with open(path, encoding="utf-8-sig") as fh:
                data = json.load(fh)
            if not isinstance(data, list):
                raise FileLevelError("JSON input must be a list of objects")
            records = []
            for i, item in enumerate(data, 1):
                if not isinstance(item, dict):
                    raise FileLevelError(f"JSON item {i} is not an object")
                records.append({f: ("" if item.get(f) is None else str(item.get(f)))
                                for f in FIELDS})
            return records
        with open(path, encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            header = reader.fieldnames or []
            missing = [f for f in FIELDS if f not in header]
            if missing:
                raise FileLevelError("missing required column(s): " + ", ".join(missing))
            return [{f: (row.get(f) or "") for f in FIELDS} for row in reader]
    except FileNotFoundError:
        raise FileLevelError(f"input file not found: {path}")
    except (json.JSONDecodeError, UnicodeDecodeError, csv.Error) as exc:
        raise FileLevelError(f"cannot parse input: {exc}")


def validate(rec, seen_events):
    """Return list of problems (empty list = valid). Strict: no trimming, no case-folding."""
    p = []
    for f in FIELDS:
        if rec[f] == "" or rec[f].strip() == "":
            p.append(f"{f} is missing/blank")
    if rec["event_id"].strip() and not RE_EVENT.match(rec["event_id"]):
        p.append(f"event_id '{rec['event_id']}' does not match EVENT-NNNN")
    if rec["lead_id"].strip() and not RE_LEAD.match(rec["lead_id"]):
        p.append(f"lead_id '{rec['lead_id']}' does not match LEAD-NNNN")
    if rec["segment"].strip() and rec["segment"] not in SEGMENT_TEAM:
        p.append(f"segment '{rec['segment']}' not in {sorted(SEGMENT_TEAM)}")
    if rec["status"].strip() and rec["status"] not in VALID_STATUS:
        p.append(f"status '{rec['status']}' not in {list(VALID_STATUS)}")
    if rec["attempt"].strip():
        if not re.fullmatch(r"[0-9]+", rec["attempt"]):
            p.append(f"attempt '{rec['attempt']}' is not a whole number")
        elif not 1 <= int(rec["attempt"]) <= MAX_ATTEMPT:
            p.append(f"attempt {rec['attempt']} outside allowed range 1-{MAX_ATTEMPT}")
    if rec["event_id"] and rec["event_id"] in seen_events:
        p.append(f"duplicate event_id '{rec['event_id']}' (first seen in record {seen_events[rec['event_id']]})")
    return p


def route(rec):
    """Apply routing rules R1-R4 to a VALID record. Order matters (first match wins)."""
    seg, status, attempt = rec["segment"], rec["status"], int(rec["attempt"])
    if status == "closed":
        return "ARCHIVED", ARCHIVE_OWNER, "R1", "status=closed: no further owner action"
    if attempt == MAX_ATTEMPT:
        return ("ESCALATED", SEGMENT_LEAD[seg], "R2",
                f"status={status} and attempt={MAX_ATTEMPT} (max): escalate to team lead")
    if status == "open":
        return ("ROUTED_ACTIVE", SEGMENT_TEAM[seg], "R3",
                f"status=open, attempt={attempt}: assign to segment team")
    return ("AWAITING_FOLLOW_UP", SEGMENT_TEAM[seg], "R4",
            f"status=pending, attempt={attempt}: segment team follows up")


def process(records):
    out, seen = [], {}
    for idx, rec in enumerate(records, 1):
        problems = validate(rec, seen)
        if rec["event_id"] and rec["event_id"] not in seen:
            seen[rec["event_id"]] = idx
        row = dict(rec)
        if problems:
            row.update(validation_result="INVALID", route_state="EXCEPTION_REVIEW",
                       owner=EXCEPTION_OWNER, rule_id="EX", reason="; ".join(problems))
        else:
            state, owner, rule, why = route(rec)
            row.update(validation_result="VALID", route_state=state, owner=owner,
                       rule_id=rule, reason=why)
        out.append(row)
    return out


def write_output(rows, path):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=OUT_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def summary(rows):
    c = Counter(r["route_state"] for r in rows)
    lines = [f"records processed : {len(rows)}",
             f"valid             : {sum(r['validation_result']=='VALID' for r in rows)}",
             f"exceptions        : {c.get('EXCEPTION_REVIEW', 0)}"]
    for s in ("ARCHIVED", "ROUTED_ACTIVE", "AWAITING_FOLLOW_UP", "ESCALATED", "EXCEPTION_REVIEW"):
        lines.append(f"  {s:<20}: {c.get(s, 0)}")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--input", required=True, help="CSV or JSON file of lead events")
    ap.add_argument("--output", required=True, help="CSV file to write routed results")
    args = ap.parse_args(argv)
    try:
        records = load_records(args.input)
    except FileLevelError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    rows = process(records)
    write_output(rows, args.output)
    print(summary(rows))
    if not records:
        print("WARNING: input has zero records; header-only output written", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
