#!/usr/bin/env python3
"""Regenerate tracker.html from tracker.md. Run this any time tracker.md changes."""
import re

PROJECT = "/Users/hariprashadravikumar/Antigravity-Projects/n8n-job-pipeline"

with open(f"{PROJECT}/tracker.md") as f:
    lines = [l.rstrip("\n") for l in f if l.strip()]

table_lines = [l for l in lines if l.startswith("|")]
header_cells = [c.strip() for c in table_lines[0].strip("|").split("|")]
rows = []
for line in table_lines[2:]:
    cells = [c.strip() for c in line.strip("|").split("|")]
    rows.append(cells)

STATUS_CLASS = {
    "New": "status-new",
    "Error - Review": "status-error",
}

def render_cell(col_name, value):
    if col_name == "Status":
        cls = STATUS_CLASS.get(value, "status-other")
        return f'<td><span class="badge {cls}">{value}</span></td>'
    if col_name == "Fit Score":
        try:
            score = int(value)
            pct = max(0, min(100, score))
            color = "#22c55e" if score >= 70 else "#eab308" if score >= 40 else "#ef4444"
            return (f'<td><div class="score-wrap">'
                    f'<div class="score-bar"><div class="score-fill" style="width:{pct}%;background:{color}"></div></div>'
                    f'<span class="score-num">{score}</span></div></td>')
        except ValueError:
            return f"<td>{value}</td>"
    if col_name == "Link":
        m = re.search(r"\[Link\]\(([^)]+)\)", value)
        if m:
            return f'<td><a class="joblink" href="{m.group(1)}" target="_blank" rel="noopener">Open ↗</a></td>'
        return f"<td>{value}</td>"
    return f"<td>{value}</td>"

thead = "".join(f"<th>{h}</th>" for h in header_cells)
tbody_rows = []
for r in rows:
    cells_html = "".join(render_cell(header_cells[i], r[i] if i < len(r) else "") for i in range(len(header_cells)))
    tbody_rows.append(f"<tr>{cells_html}</tr>")
tbody = "\n".join(tbody_rows)

new_count = sum(1 for r in rows if r and r[0] == "New")
error_count = sum(1 for r in rows if r and r[0] == "Error - Review")

html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Job Application Tracker</title>
<style>
  :root {{
    --bg: #0b0d12;
    --panel: #12151c;
    --border: #232733;
    --text: #e6e8ee;
    --muted: #8a92a6;
    --accent: #7c9eff;
  }}
  @media (prefers-color-scheme: light) {{
    :root {{
      --bg: #f5f6f8;
      --panel: #ffffff;
      --border: #e3e5eb;
      --text: #1a1d24;
      --muted: #666f85;
      --accent: #3b5fe0;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: var(--bg);
    color: var(--text);
    padding: 32px 24px 64px;
  }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  .subtitle {{ color: var(--muted); font-size: 13px; margin-bottom: 20px; }}
  .stats {{ display: flex; gap: 12px; margin-bottom: 20px; flex-wrap: wrap; }}
  .stat {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 10px 16px;
    font-size: 13px;
    color: var(--muted);
  }}
  .stat b {{ color: var(--text); font-size: 15px; display: block; }}
  .table-wrap {{
    overflow-x: auto;
    border: 1px solid var(--border);
    border-radius: 12px;
    background: var(--panel);
  }}
  table {{ border-collapse: collapse; width: 100%; font-size: 13px; min-width: 900px; }}
  th {{
    text-align: left;
    padding: 10px 14px;
    color: var(--muted);
    font-weight: 600;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
  }}
  td {{
    padding: 10px 14px;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
    max-width: 320px;
  }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: rgba(124,158,255,0.05); }}
  .badge {{
    display: inline-block;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    white-space: nowrap;
  }}
  .status-new {{ background: rgba(34,197,94,0.15); color: #22c55e; }}
  .status-error {{ background: rgba(239,68,68,0.15); color: #ef4444; }}
  .status-other {{ background: rgba(138,146,166,0.15); color: var(--muted); }}
  .score-wrap {{ display: flex; align-items: center; gap: 8px; min-width: 90px; }}
  .score-bar {{ width: 50px; height: 6px; border-radius: 3px; background: var(--border); overflow: hidden; }}
  .score-fill {{ height: 100%; border-radius: 3px; }}
  .score-num {{ font-variant-numeric: tabular-nums; color: var(--muted); font-size: 12px; }}
  .joblink {{
    color: var(--accent);
    text-decoration: none;
    font-weight: 600;
    white-space: nowrap;
  }}
  .joblink:hover {{ text-decoration: underline; }}
  .empty {{ padding: 40px; text-align: center; color: var(--muted); }}
</style>
</head>
<body>
  <h1>Job Application Tracker</h1>
  <div class="subtitle">Generated from tracker.md — re-run render_tracker.py after each pipeline run to refresh.</div>
  <div class="stats">
    <div class="stat"><b>{len(rows)}</b>Total rows</div>
    <div class="stat"><b>{new_count}</b>New</div>
    <div class="stat"><b>{error_count}</b>Error - Review</div>
  </div>
  <div class="table-wrap">
    {"<table><thead><tr>" + thead + "</tr></thead><tbody>" + tbody + "</tbody></table>" if rows else '<div class="empty">No rows yet — run the workflow to populate tracker.md.</div>'}
  </div>
</body>
</html>
"""

with open(f"{PROJECT}/tracker.html", "w") as f:
    f.write(html)

print(f"Wrote {PROJECT}/tracker.html with {len(rows)} rows")
