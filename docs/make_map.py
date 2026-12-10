"""Generates docs/workflow-map.png and docs/workflow-map.svg (needs matplotlib)."""
import os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
fig, ax = plt.subplots(figsize=(16, 11)); ax.set_xlim(0, 162); ax.set_ylim(0, 110); ax.axis("off")
NAVY, BLUE, GREEN, AMBER, RED, GREY = "#0f172a", "#2563eb", "#15803d", "#b45309", "#b91c1c", "#475569"

def box(x, y, w, h, text, fc, ec, fs=10, tc="white", bold=False):
    ax.add_patch(FancyBboxPatch((x - w/2, y - h/2), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=fc, ec=ec, lw=1.6))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=tc, fontweight="bold" if bold else "normal", linespacing=1.4)

def dia(x, y, w, h, text, fs=10):
    ax.add_patch(Polygon([(x, y+h/2), (x+w/2, y), (x, y-h/2), (x-w/2, y)], fc="#eff6ff", ec=BLUE, lw=1.6))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=NAVY, linespacing=1.3)

def arr(x1, y1, x2, y2, label=None, lx=0, ly=0):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.6))
    if label:
        ax.text((x1+x2)/2 + lx, (y1+y2)/2 + ly, label, fontsize=10, color=BLUE, fontweight="bold", ha="center", va="center")

ax.text(80, 106, "Lead Routing Workflow Map  -  states and owner rules", ha="center", fontsize=18, fontweight="bold", color=NAVY)
ax.text(80, 102.3, "SWYNEX Task 01 'Map workflow'  |  synthetic practice data only  |  rules are evaluated top to bottom, first match wins",
        ha="center", fontsize=10, color=GREY)

X = 40
box(X, 93, 62, 7, "STEP 1  Lead event received\nCSV / JSON: event_id, lead_id, segment, status, attempt", NAVY, NAVY, 9.5, bold=True)
arr(X, 89.3, X, 85.5)
box(X, 80.5, 54, 9, "STEP 2  Validate record (V1-V6)\nV1 no blank field   V2 event_id=EVENT-NNNN  V3 lead_id=LEAD-NNNN\nV4 segment known   V5 status in open/pending/closed\nV6 attempt whole number 1-3 + event_id not duplicated", BLUE, BLUE, 8.5)
arr(X, 75.8, X, 71.5)
dia(X, 66, 40, 11, "Record valid?")
arr(X+20, 66, 73.5, 66, "NO", 0, 1.6)
box(90, 66, 32, 10.5, "EXCEPTION_REVIEW\nOwner: Data Steward\n(Exception Queue)  rule EX\nNothing guessed or filled in", RED, RED, 9, bold=True)

arr(X, 60.5, X, 56.5, "YES", 4, 0)
dia(X, 51, 40, 11, "status = closed?")
arr(X+20, 51, 73.5, 51, "YES", 0, 1.6)
box(90, 51, 32, 9, "ARCHIVED   (rule R1)\nOwner: none - no action\nbeats every later rule", GREY, GREY, 9, bold=True)

arr(X, 45.5, X, 41.5, "NO", 4, 0)
dia(X, 36, 40, 11, "attempt = 3\n(maximum)?")
arr(X+20, 36, 73.5, 36, "YES", 0, 1.6)
box(90, 36, 32, 10, "ESCALATED   (rule R2)\nOwner: <Segment> Team Lead\nopen or pending, last try", AMBER, AMBER, 9, bold=True)

arr(X, 30.5, X, 26.5, "NO", 4, 0)
dia(X, 21, 40, 11, "status = open?")
arr(X+20, 21, 73.5, 21, "YES", 0, 1.6)
box(90, 21, 32, 10, "ROUTED_ACTIVE   (rule R3)\nOwner: <Segment> Sales Team\nopen, attempt 1-2", GREEN, GREEN, 9, bold=True)
arr(X, 15.5, X, 11.5, "NO  (pending)", 9, 0)
box(X, 7.5, 44, 8, "AWAITING_FOLLOW_UP   (rule R4)\nOwner: <Segment> Sales Team\npending, attempt 1-2", GREEN, GREEN, 9, bold=True)

# owner table
tx, ty = 110, 82
ax.add_patch(FancyBboxPatch((tx, ty-27), 49, 33, boxstyle="round,pad=0.4,rounding_size=1.5", fc="#f8fafc", ec=NAVY, lw=1.6))
ax.text(tx+24.5, ty+3.5, "OWNER RULES  (segment decides the owner)", ha="center", fontsize=10.5, fontweight="bold", color=NAVY)
rows = [("Segment", "Sales Team (R3, R4)", "Team Lead (R2)"),
        ("Enterprise", "Enterprise Sales Team", "Enterprise Team Lead"),
        ("Mid-market", "Mid-Market Sales Team", "Mid-Market Team Lead"),
        ("Small business", "SMB Sales Team", "SMB Team Lead")]
for i, (a, b, c) in enumerate(rows):
    yy = ty - 1.5 - i*5.2
    w = "bold" if i == 0 else "normal"
    ax.text(tx+1.5, yy, a, fontsize=8, fontweight=w, color=NAVY, va="center")
    ax.text(tx+13, yy, b, fontsize=8, fontweight=w, color=NAVY, va="center")
    ax.text(tx+31, yy, c, fontsize=8, fontweight=w, color=NAVY, va="center")
ax.text(tx+1.5, ty-23, "Closed -> no owner.  Invalid -> Data Steward.\nSegment is never guessed; unknown segment = exception.", fontsize=8.5, color=GREY, va="center")

# practice data legend
ax.add_patch(FancyBboxPatch((tx, 8), 49, 26, boxstyle="round,pad=0.4,rounding_size=1.5", fc="#f8fafc", ec=NAVY, lw=1.6))
ax.text(tx+24.5, 31, "RESULT ON practice-data.csv (24 records)", ha="center", fontsize=10.5, fontweight="bold", color=NAVY)
for i, (lab, n, col) in enumerate([("ARCHIVED", 9, GREY), ("ROUTED_ACTIVE", 5, GREEN), ("AWAITING_FOLLOW_UP", 5, GREEN),
                                   ("ESCALATED", 5, AMBER), ("EXCEPTION_REVIEW", 0, RED)]):
    yy = 26.5 - i*4
    ax.add_patch(plt.Rectangle((tx+2, yy-1.2), 2.4, 2.4, fc=col, ec=col))
    ax.text(tx+6, yy, f"{lab}", fontsize=9.5, va="center", color=NAVY)
    ax.text(tx+44, yy, str(n), fontsize=10, va="center", ha="right", color=NAVY, fontweight="bold")

fig.savefig(os.path.join(HERE, "workflow-map.png"), dpi=140, bbox_inches="tight", facecolor="white")
fig.savefig(os.path.join(HERE, "workflow-map.svg"), bbox_inches="tight", facecolor="white")
