#!/usr/bin/env python3
"""Runs every validation case against the real CLI (src/route_leads.py), compares
observed vs expected, and writes validation/validation-template.csv + logs.
Expected values are written BEFORE running and are derived by hand from docs/workflow-map.md.
pass_fail is computed, never typed in. Run from the repo root:  python3 src/run_validation.py
"""
import csv, hashlib, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "src", "route_leads.py")
SYN = os.path.join(ROOT, "input", "synthetic")
LOGS = os.path.join(ROOT, "validation", "logs")
OUT = os.path.join(ROOT, "output")
for d in (SYN, LOGS, OUT):
    os.makedirs(d, exist_ok=True)

HDR = "event_id,lead_id,segment,status,attempt\n"

def write(name, text):
    p = os.path.join(SYN, name)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return p

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def run(inp, outp):
    r = subprocess.run([sys.executable, CLI, "--input", inp, "--output", outp],
                       capture_output=True, text=True)
    rows = []
    if os.path.exists(outp):
        with open(outp, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    return r.returncode, r.stdout, r.stderr, rows

def rel(p):
    return os.path.relpath(p, ROOT).replace(os.sep, "/")

def states(rows):
    d = {}
    for r in rows:
        d[r["route_state"]] = d.get(r["route_state"], 0) + 1
    return dict(sorted(d.items()))

results = []
def record(tid, case, expected, observed, ok, inp, outp, rc, so, se, rows):
    log = os.path.join(LOGS, f"{tid}.txt")
    with open(log, "w", encoding="utf-8") as f:
        f.write(f"TEST {tid}: {case}\nINPUT : {rel(inp)}\nOUTPUT: {rel(outp)}\n")
        f.write(f"COMMAND: python3 src/route_leads.py --input {rel(inp)} --output {rel(outp)}\n")
        f.write(f"EXIT CODE: {rc}\n--- stdout ---\n{so}--- stderr ---\n{se}")
        f.write("--- output rows (event_id | state | owner | rule | reason) ---\n")
        for r in rows:
            f.write(f"{r['event_id'] or '<blank>'} | {r['route_state']} | {r['owner']} | {r['rule_id']} | {r['reason']}\n")
        f.write(f"--- expected ---\n{expected}\n--- observed ---\n{observed}\n--- result: {'PASS' if ok else 'FAIL'} ---\n")
    results.append(dict(test_id=tid, test_case=case, expected=expected, observed=observed,
                        pass_fail="PASS" if ok else "FAIL",
                        evidence=f"{rel(log)}; input {rel(inp)}; output {rel(outp)}"))

def case(tid, name, inp, expected_text, check):
    outp = os.path.join(OUT, f"test-{tid}-output.csv")
    rc, so, se, rows = run(inp, outp)
    ok, observed = check(rc, rows, so, se)
    record(tid, name, expected_text, observed, ok, inp, outp, rc, so, se, rows)

# --- hand-derived expectations -------------------------------------------------
PRACTICE = os.path.join(ROOT, "input", "practice-data.csv")
EXP_COUNTS = {"ARCHIVED": 9, "AWAITING_FOLLOW_UP": 5, "ESCALATED": 5, "ROUTED_ACTIVE": 5}

# T01 normal
def c01(rc, rows, so, se):
    by = {r["event_id"]: r for r in rows}
    spot = [("EVENT-0003", "ROUTED_ACTIVE", "Enterprise Sales Team"),
            ("EVENT-0012", "ESCALATED", "Enterprise Team Lead"),
            ("EVENT-0018", "AWAITING_FOLLOW_UP", "Mid-Market Sales Team"),
            ("EVENT-0001", "ARCHIVED", "No owner (archived)")]
    ok = (rc == 0 and len(rows) == 24 and states(rows) == EXP_COUNTS
          and all(by[e]["route_state"] == s and by[e]["owner"] == o for e, s, o in spot))
    return ok, f"exit {rc}; {len(rows)} rows; states {states(rows)}; spot-checks " + \
        ", ".join(f"{e}->{by[e]['route_state']}/{by[e]['owner']}" for e, _, _ in spot)
case("T01", "Normal input (practice-data.csv, 24 records)", PRACTICE,
     "exit 0; 24 rows; ARCHIVED 9, AWAITING_FOLLOW_UP 5, ESCALATED 5, ROUTED_ACTIVE 5, 0 exceptions; "
     "EVENT-0003->ROUTED_ACTIVE/Enterprise Sales Team, EVENT-0012->ESCALATED/Enterprise Team Lead, "
     "EVENT-0018->AWAITING_FOLLOW_UP/Mid-Market Sales Team, EVENT-0001->ARCHIVED/No owner (archived)", c01)

# T02 empty input (header only)
p = write("empty-header-only.csv", HDR)
def c02(rc, rows, so, se):
    ok = rc == 2 and rows == [] and "zero records" in se
    return ok, f"exit {rc}; {len(rows)} output rows; stderr: {se.strip()}"
case("T02", "Missing or empty input: header-only file, no records", p,
     "exit 2 (empty-input warning); header-only output with 0 rows; stderr says 'zero records'; no crash", c02)

# T03 constraint violation: attempt above documented max
p = write("attempt-over-max.csv", HDR + "EVENT-9001,LEAD-9001,Enterprise,open,4\n")
def c03(rc, rows, so, se):
    r = rows[0] if rows else {}
    ok = rc == 0 and len(rows) == 1 and r.get("route_state") == "EXCEPTION_REVIEW" and \
        r.get("owner") == "Data Steward (Exception Queue)" and "outside allowed range 1-3" in r.get("reason", "")
    return ok, f"exit {rc}; {r.get('route_state')} / {r.get('owner')} / rule {r.get('rule_id')}; reason: {r.get('reason')}"
case("T03", "Constraint violation: attempt=4 (documented range is 1-3)", p,
     "exit 0; EVENT-9001 -> EXCEPTION_REVIEW owned by Data Steward (Exception Queue), rule EX, reason cites range 1-3; not routed to a sales owner", c03)

# T04 blank field value must not be silently replaced
p = write("blank-segment.csv", HDR + "EVENT-9002,LEAD-9002,,open,1\n")
def c04(rc, rows, so, se):
    r = rows[0]
    ok = rc == 0 and r["route_state"] == "EXCEPTION_REVIEW" and r["segment"] == "" and "segment is missing/blank" in r["reason"]
    return ok, f"exit {rc}; {r['route_state']}; segment value kept as '{r['segment']}'; reason: {r['reason']}"
case("T04", "Missing value: blank segment is flagged, not filled in", p,
     "EXCEPTION_REVIEW; segment cell remains empty in output (no default substituted); reason 'segment is missing/blank'", c04)

# T05 missing required column
p = write("missing-column.csv", "event_id,lead_id,segment,status\nEVENT-9003,LEAD-9003,Enterprise,open\n")
def c05(rc, rows, so, se):
    ok = rc == 1 and "missing required column(s): attempt" in se
    return ok, f"exit {rc}; stderr: {se.strip()}"
case("T05", "Missing input column: 'attempt' absent from file", p,
     "exit 1; stderr 'ERROR: missing required column(s): attempt'; no output rows produced", c05)

# T06 invalid status and wrong case
p = write("invalid-status-segment.csv", HDR + "EVENT-9004,LEAD-9004,Enterprise,Open,1\nEVENT-9005,LEAD-9005,Startup,open,1\n")
def c06(rc, rows, so, se):
    ok = rc == 0 and [r["route_state"] for r in rows] == ["EXCEPTION_REVIEW"] * 2 and \
        "status 'Open' not in" in rows[0]["reason"] and "segment 'Startup' not in" in rows[1]["reason"]
    return ok, f"exit {rc}; states {[r['route_state'] for r in rows]}; reasons: {[r['reason'] for r in rows]}"
case("T06", "Constraint violation: status 'Open' (wrong case) and unknown segment 'Startup'", p,
     "both rows EXCEPTION_REVIEW; reasons cite status 'Open' and segment 'Startup' (strict matching, no silent case-fixing)", c06)

# T07 duplicate event_id
p = write("duplicate-event.csv", HDR + "EVENT-9006,LEAD-9006,Mid-market,open,1\nEVENT-9006,LEAD-9007,Mid-market,pending,2\n")
def c07(rc, rows, so, se):
    ok = rc == 0 and rows[0]["route_state"] == "ROUTED_ACTIVE" and rows[1]["route_state"] == "EXCEPTION_REVIEW" and "duplicate event_id" in rows[1]["reason"]
    return ok, f"exit {rc}; row1 {rows[0]['route_state']}; row2 {rows[1]['route_state']} ({rows[1]['reason']})"
case("T07", "Constraint violation: duplicate event_id", p,
     "first occurrence ROUTED_ACTIVE; second occurrence EXCEPTION_REVIEW with 'duplicate event_id'", c07)

# T08 rule precedence: closed beats attempt=3 escalation; boundaries 2 vs 3
p = write("rule-boundaries.csv", HDR +
          "EVENT-9010,LEAD-9010,Enterprise,closed,3\n"
          "EVENT-9011,LEAD-9011,Small business,open,3\n"
          "EVENT-9012,LEAD-9012,Small business,open,2\n"
          "EVENT-9013,LEAD-9013,Mid-market,pending,3\n"
          "EVENT-9014,LEAD-9014,Mid-market,pending,1\n")
def c08(rc, rows, so, se):
    got = [(r["route_state"], r["owner"], r["rule_id"]) for r in rows]
    exp = [("ARCHIVED", "No owner (archived)", "R1"), ("ESCALATED", "SMB Team Lead", "R2"),
           ("ROUTED_ACTIVE", "SMB Sales Team", "R3"), ("ESCALATED", "Mid-Market Team Lead", "R2"),
           ("AWAITING_FOLLOW_UP", "Mid-Market Sales Team", "R4")]
    return rc == 0 and got == exp, f"exit {rc}; {got}"
case("T08", "Rule precedence & boundaries (closed+attempt 3, attempt 2 vs 3)", p,
     "[(ARCHIVED, No owner (archived), R1), (ESCALATED, SMB Team Lead, R2), (ROUTED_ACTIVE, SMB Sales Team, R3), "
     "(ESCALATED, Mid-Market Team Lead, R2), (AWAITING_FOLLOW_UP, Mid-Market Sales Team, R4)]", c08)

# T09 JSON input gives identical routing to CSV
JSONP = os.path.join(ROOT, "input", "mock-input.json")
def c09(rc, rows, so, se):
    ref = [r for r in csv.DictReader(open(os.path.join(OUT, "test-T01-output.csv"), encoding="utf-8"))]
    ok = rc == 0 and rows == ref and len(rows) == 24
    return ok, f"exit {rc}; {len(rows)} rows; identical to T01 CSV output: {rows == ref}"
case("T09", "JSON input (mock-input.json) routes identically to practice-data.csv", JSONP,
     "exit 0; 24 rows; output identical to T01 (same fields, states, owners)", c09)

# T10 original input not modified
def c10(rc, rows, so, se):
    return True, ""
before = sha(PRACTICE)
outp = os.path.join(OUT, "test-T10-output.csv")
rc, so, se, rows = run(PRACTICE, outp)
after = sha(PRACTICE)
record("T10", "Original input is never modified (SHA-256 before/after run)",
       "SHA-256 of input/practice-data.csv identical before and after processing",
       f"before {before[:16]}...; after {after[:16]}...; identical: {before == after}",
       before == after and rc == 0, PRACTICE, outp, rc, so, se, rows)

# T11 deterministic / repeatable
a, b = os.path.join(OUT, "test-T11-run1.csv"), os.path.join(OUT, "test-T11-run2.csv")
run(PRACTICE, a); rc, so, se, rows = run(PRACTICE, b)
same = open(a, "rb").read() == open(b, "rb").read()
record("T11", "Reproducibility: two runs give byte-identical output",
       "run 1 and run 2 output files are byte-identical",
       f"byte-identical: {same}", same and rc == 0, PRACTICE, b, rc, so, se, rows)
for f in (a, b):
    os.remove(f)

# write results
fields = ["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"]
with open(os.path.join(ROOT, "validation", "validation-template.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n"); w.writeheader(); w.writerows(results)

# canonical deliverable output = T01 run on the practice file
import shutil
shutil.copy(os.path.join(OUT, "test-T01-output.csv"), os.path.join(OUT, "routed-leads.csv"))
for r in results:
    print(f"{r['test_id']}  {r['pass_fail']}  {r['test_case']}")
failed = [r for r in results if r["pass_fail"] != "PASS"]
print(f"\n{len(results)-len(failed)}/{len(results)} passed")
sys.exit(1 if failed else 0)
