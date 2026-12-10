# SWYNEX-Map-workflow  -  Lead Routing: Map Workflow (Task 01)

Simulated lead-routing project for the SWYNEX AI Workflow Automation Internship.
**All data is synthetic/fictional. No credentials, personal data, real accounts or production systems are used.**

**Deliverable:** the workflow map defining lead routing states and owner rules -> [`docs/workflow-map.md`](docs/workflow-map.md) (+ [`png`](docs/workflow-map.png) / [`svg`](docs/workflow-map.svg)).
The rules are also implemented and tested in code, so the map is proven, not just drawn.

## What is in this repository

| Path | Purpose |
|---|---|
| `docs/workflow-map.md`, `.png`, `.svg` | **Workflow map**: states, owner rules, rule order, validation checks, original-to-output flow |
| `input/practice-data.csv`, `data-dictionary.csv`, `mock-input.json` | Original supplied inputs (unchanged) |
| `input/synthetic/` | Synthetic test inputs I created for the edge cases (labeled synthetic) |
| `src/route_leads.py` | Routing script (Python standard library only) |
| `src/run_validation.py` | Runs all tests against the real script and records results |
| `output/routed-leads.csv` | **Working output** for the 24 practice records |
| `output/test-Txx-output.csv` | Output of each validation case |
| `validation/validation-template.csv` | Completed validation table (expected / observed / pass_fail / evidence) |
| `validation/logs/Txx.txt` | Test logs (command, exit code, stdout/stderr, output rows) |
| `docs/make_map.py` | Regenerates the map image (needs `matplotlib`) |

## Tools
Python 3.8+ (standard library only for routing and tests), matplotlib (only for the map image), Markdown + Mermaid.

## Steps taken
1. Read the task brief, learning guide, checklist, data dictionary and validation template.
2. Profiled `practice-data.csv`: 24 records, 5 fields, no blanks, no duplicates; segments Enterprise / Mid-market / Small business; statuses open / pending / closed; attempts 1-3. `mock-input.json` holds the same 24 records.
3. Documented assumptions (below) **before** writing any rules.
4. Defined 5 routing states, 4 routing rules + 1 exception rule, and the owner table (`docs/workflow-map.md`).
5. Implemented the rules in `src/route_leads.py` and wrote the working output.
6. Wrote the expected result for each test by hand, then ran 11 cases against the real script. `pass_fail` is computed by comparing expected to observed.

## How to reproduce
```bash
git clone <this repo> && cd SWYNEX-Map-workflow
python3 src/route_leads.py --input input/practice-data.csv --output output/routed-leads.csv
python3 src/run_validation.py        # runs T01-T11, rewrites validation/ and output/test-*.csv, exit 0 if all pass
```
Script exit codes: `0` OK, `1` file-level error (missing file/column, unreadable), `2` input had zero records.

## Assumptions (A) and decisions
- **A1** The data dictionary gives no business meaning for `status` and `attempt` beyond "fictional practice value", so I treat `open` = being worked, `pending` = waiting on a follow-up, `closed` = finished, and `attempt` = the contact attempt number.
- **A2** Identifiers are preserved as text (per the data dictionary) and never reformatted.
- **A3** The observed range of `attempt` is 1-3, so **3 is assumed to be the maximum** attempt. Values outside 1-3 are exceptions. This is an assumption to confirm with the "client".
- **A4** Segment decides the owner. Team names are fictional placeholders.
- **A5** `closed` leads need no owner, even at attempt 3 (R1 before R2).
- **A6** Matching is strict. `Open`, ` open`, or `startup` are exceptions, not silently corrected. Blank values are flagged and left blank, never filled in (per the learning guide).
- **A7** A repeated `event_id` is an exception for the second occurrence. A repeated `lead_id` is allowed (a lead can have several events).

## Validation summary (all 11 pass)
| ID | Case | Result |
|---|---|---|
| T01 | Normal input, 24 records | PASS |
| T02 | Empty input (header only) | PASS |
| T03 | Constraint violation: attempt = 4 | PASS |
| T04 | Blank segment kept blank and flagged | PASS |
| T05 | Missing `attempt` column | PASS |
| T06 | Wrong-case status + unknown segment | PASS |
| T07 | Duplicate event_id | PASS |
| T08 | Rule precedence / boundaries | PASS |
| T09 | JSON input = CSV result | PASS |
| T10 | Original input unmodified (SHA-256) | PASS |
| T11 | Two runs byte-identical | PASS |

Full expected/observed/evidence text: `validation/validation-template.csv`; raw logs: `validation/logs/`.

## Explanation of changes (original -> output)
The original five columns are copied unchanged. Five columns are **added**: `validation_result`, `route_state`, `owner`, `rule_id`, `reason`. No row was removed, reordered or edited, and no missing value was replaced.

## Limitations
- Team names, the attempt maximum and state meanings are assumptions (A1, A3, A4); a real engagement would confirm them.
- Rules use only segment, status and attempt. There is no scoring, SLA timing, capacity balancing or time-based escalation because the data has no dates or values.
- Routing is a simulation that writes a CSV; nothing is sent to a CRM or any real system.
- Tests cover the documented rules and edge cases, not every possible malformed file (e.g. very large files, other encodings beyond UTF-8).
