# Workflow Map - Lead Routing States and Owner Rules

> All data is **synthetic** (fictional practice case). Image version: [`workflow-map.png`](workflow-map.png) / [`workflow-map.svg`](workflow-map.svg).

![Workflow map](workflow-map.png)

## 1. Flow (Mermaid - renders on GitHub)

```mermaid
flowchart TD
    A["1. Lead event received<br/>CSV or JSON: event_id, lead_id, segment, status, attempt"] --> B["2. Validate record V1-V6"]
    B --> C{"Record valid?"}
    C -- NO --> X["EXCEPTION_REVIEW<br/>Owner: Data Steward - rule EX"]
    C -- YES --> D{"status = closed?"}
    D -- YES --> R1["ARCHIVED<br/>Owner: none - rule R1"]
    D -- NO --> E{"attempt = 3 (max)?"}
    E -- YES --> R2["ESCALATED<br/>Owner: Segment Team Lead - rule R2"]
    E -- NO --> F{"status = open?"}
    F -- YES --> R3["ROUTED_ACTIVE<br/>Owner: Segment Sales Team - rule R3"]
    F -- "NO (pending)" --> R4["AWAITING_FOLLOW_UP<br/>Owner: Segment Sales Team - rule R4"]
```

## 2. Routing states

| State | Meaning | Set by |
|---|---|---|
| `EXCEPTION_REVIEW` | Record failed validation; a human must fix the data. Nothing is guessed. | rule EX |
| `ARCHIVED` | Lead is closed; no owner action needed. | R1 |
| `ESCALATED` | Open/pending lead on its last allowed attempt (3); a team lead takes over. | R2 |
| `ROUTED_ACTIVE` | Open lead, attempt 1-2; segment sales team works it. | R3 |
| `AWAITING_FOLLOW_UP` | Pending lead, attempt 1-2; segment sales team follows up. | R4 |

## 3. Owner rules (segment decides the owner)

| Segment | Owner for R3 / R4 | Owner for R2 (escalation) |
|---|---|---|
| Enterprise | Enterprise Sales Team | Enterprise Team Lead |
| Mid-market | Mid-Market Sales Team | Mid-Market Team Lead |
| Small business | SMB Sales Team | SMB Team Lead |

Special owners: `ARCHIVED` -> *No owner (archived)*; `EXCEPTION_REVIEW` -> *Data Steward (Exception Queue)*.

## 4. Rules in evaluation order (first match wins)

| Order | Rule | Condition | Result state | Owner |
|---|---|---|---|---|
| 0 | EX | any validation check V1-V6 fails | EXCEPTION_REVIEW | Data Steward (Exception Queue) |
| 1 | R1 | status = closed | ARCHIVED | No owner (archived) |
| 2 | R2 | attempt = 3 (and status open/pending) | ESCALATED | Segment Team Lead |
| 3 | R3 | status = open (attempt 1-2) | ROUTED_ACTIVE | Segment Sales Team |
| 4 | R4 | status = pending (attempt 1-2) | AWAITING_FOLLOW_UP | Segment Sales Team |

Precedence note: R1 sits before R2, so a **closed** lead with attempt 3 is archived, not escalated (EVENT-0015 and EVENT-0019 show this; test T08 proves it).

## 5. Validation checks (rule EX)

| ID | Check |
|---|---|
| V1 | No field is blank or missing |
| V2 | `event_id` matches `EVENT-NNNN` |
| V3 | `lead_id` matches `LEAD-NNNN` |
| V4 | `segment` is exactly `Enterprise`, `Mid-market` or `Small business` |
| V5 | `status` is exactly `open`, `pending` or `closed` (lower case) |
| V6 | `attempt` is a whole number 1-3, and `event_id` is not repeated |

## 6. Original-to-output workflow

```
input/practice-data.csv  (original, never edited, SHA-256 checked in T10)
   |  python3 src/route_leads.py --input ... --output ...
   v
load_records -> validate (V1-V6) -> route (R1-R4) / exception (EX) -> write
   v
output/routed-leads.csv   = original 5 columns (unchanged text)
                          + validation_result, route_state, owner, rule_id, reason
```

## 7. Result on the 24 practice records

| State | Count | Event IDs |
|---|---|---|
| ARCHIVED | 9 | 0001, 0006, 0007, 0009, 0014, 0015, 0019, 0020, 0024 |
| ROUTED_ACTIVE | 5 | 0003, 0004, 0005, 0010, 0022 |
| AWAITING_FOLLOW_UP | 5 | 0002, 0008, 0018, 0021, 0023 |
| ESCALATED | 5 | 0011, 0012, 0013, 0016, 0017 |
| EXCEPTION_REVIEW | 0 | - |
