
import json
from pathlib import Path
from datetime import datetime
from html import escape

REPORTS = Path("reports")
OUTPUT_DIR = REPORTS / "dashboard"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def load_reports(pattern, limit=10):
    files = sorted(
        REPORTS.glob(pattern),
        key=lambda p: p.stat().st_mtime
    )[-limit:]

    results = []
    for file in files:
        try:
            results.append((json.loads(file.read_text()), file.name))
        except (json.JSONDecodeError, OSError):
            continue
    return results


def latest(data):
    return data[-1] if data else ({}, "Not available")


def safe(value):
    return escape(str(value))


def metric_card(title, value, status="normal"):
    return f"""
    <div class="metric-card">
        <span>{safe(title)}</span>
        <strong class="{status}">{safe(value)}</strong>
    </div>
    """


def line_chart(title, values, color, unit="%"):
    values = [float(v) for v in values if isinstance(v, (int, float))]

    if not values:
        return f'<section class="panel"><h3>{safe(title)}</h3><p>No historical data available.</p></section>'

    width, height = 600, 180
    maximum = max(max(values), 10)
    minimum = min(0, min(values))
    spread = max(maximum - minimum, 1)

    points = []
    for index, value in enumerate(values):
        x = 25 + index * (550 / max(len(values) - 1, 1))
        y = 145 - ((value - minimum) / spread) * 120
        points.append(f"{x:.1f},{y:.1f}")

    polyline = " ".join(points)

    return f"""
    <section class="panel">
        <h3>{safe(title)}</h3>
        <div class="chart-value">{safe(values[-1])}{safe(unit)} latest</div>
        <svg viewBox="0 0 {width} {height}" class="chart">
            <line x1="25" y1="145" x2="575" y2="145" stroke="#334155"/>
            <polyline points="{polyline}"
                fill="none" stroke="{color}"
                stroke-width="3" stroke-linejoin="round"
                stroke-linecap="round"/>
        </svg>
        <div class="chart-footer">Last {len(values)} monitoring reports</div>
    </section>
    """


jenkins_history = load_reports("jenkins_report_*.json")
ec2_history = load_reports("ec2_report_*.json")

jenkins, jenkins_file = latest(jenkins_history)
ec2, ec2_file = latest(ec2_history)

ai, ai_file = latest(load_reports("ai_remediation_*.json"))
recommendation = ai.get("recommendation", {})

ai_failure_file = max(
    REPORTS.glob("ai_failure_analysis_*.md"),
    key=lambda p: p.stat().st_mtime,
    default=None
)

ai_failure = (
    ai_failure_file.read_text()
    if ai_failure_file else "No AI failure analysis available."
)

approval_files = list((REPORTS / "remediation_pending").glob("*.json"))
approval_file = max(
    approval_files,
    key=lambda p: p.stat().st_mtime,
    default=None
)

approval = {}
if approval_file:
    try:
        approval = json.loads(approval_file.read_text())
    except (json.JSONDecodeError, OSError):
        pass

memory = ec2.get("memory", {})
alerts = ec2.get("alerts", [])

jenkins_status = str(jenkins.get("build_status", "UNKNOWN")).upper()
nginx_status = str(ec2.get("nginx_status", "UNKNOWN")).upper()
http_status = str(ec2.get("website_http_status", "UNKNOWN"))

memory_values = [
    report.get("memory", {}).get("used_percent")
    for report, _ in ec2_history
]

disk_values = [
    report.get("disk_root_used_percent")
    for report, _ in ec2_history
]

build_rows = ""
for report, filename in reversed(jenkins_history):
    status = str(report.get("build_status", "UNKNOWN")).upper()
    css = "good" if status == "SUCCESS" else "bad"
    build_rows += f"""
    <tr>
        <td>#{safe(report.get("build_number", "N/A"))}</td>
        <td><span class="status {css}">{safe(status)}</span></td>
        <td>{safe(report.get("duration_seconds", "N/A"))} sec</td>
        <td>{safe(filename)}</td>
    </tr>
    """

if not build_rows:
    build_rows = '<tr><td colspan="4">No Jenkins history available.</td></tr>'

alert_html = (
    "".join(f"<li>{safe(alert)}</li>" for alert in alerts)
    if alerts else "<li>No active monitoring alerts.</li>"
)

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI DevOps Control Center</title>
<style>
* {{ box-sizing: border-box; }}
body {{
    margin: 0; background: #0b1120; color: #e2e8f0;
    font-family: Arial, sans-serif; padding: 28px;
}}
.container {{ max-width: 1250px; margin: auto; }}
header {{
    display: flex; justify-content: space-between;
    align-items: center; flex-wrap: wrap; gap: 15px;
    margin-bottom: 28px;
}}
h1 {{ font-size: 28px; margin: 0 0 8px; }}
h2 {{ font-size: 19px; margin-top: 0; }}
h3 {{ font-size: 16px; }}
.muted, .chart-footer {{ color: #94a3b8; font-size: 12px; }}
.grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 15px; margin-bottom: 22px;
}}
.metric-card, .panel {{
    background: #172338; border: 1px solid #293b55;
    border-radius: 13px; padding: 20px;
}}
.metric-card span {{
    color: #94a3b8; font-size: 13px; display: block;
}}
.metric-card strong {{
    display: block; font-size: 25px; margin-top: 13px;
    overflow-wrap: anywhere;
}}
.good {{ color: #4ade80; }}
.bad {{ color: #fb7185; }}
.normal {{ color: #60a5fa; }}
.panel {{ margin-bottom: 20px; }}
.panels {{
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 18px;
}}
table {{ width: 100%; border-collapse: collapse; }}
td, th {{
    padding: 12px 8px; border-bottom: 1px solid #293b55;
    text-align: left; font-size: 13px; overflow-wrap: anywhere;
}}
th {{ color: #94a3b8; }}
.status {{
    padding: 4px 9px; border-radius: 20px;
    background: #253449; font-size: 11px;
}}
.chart {{ width: 100%; height: auto; margin-top: 12px; }}
.chart-value {{ color: #60a5fa; font-weight: bold; }}
ul {{ line-height: 1.9; }}
pre {{ white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.5; }}
.footer {{ color: #94a3b8; font-size: 12px; margin-top: 25px; }}
@media(max-width:750px) {{
    body {{ padding: 14px; }}
    .panels {{ grid-template-columns: 1fr; }}
    h1 {{ font-size: 22px; }}
}}
</style>
</head>
<body>
<div class="container">

<header>
<div>
<h1>AI DevOps Control Center</h1>
<div class="muted">Jenkins CI/CD | AWS EC2 | Ollama AI | Safe Remediation</div>
</div>
<div class="muted">Generated: {safe(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))}</div>
</header>

<div class="grid">
{metric_card("Jenkins Build", jenkins_status, "good" if jenkins_status == "SUCCESS" else "bad")}
{metric_card("Build Number", jenkins.get("build_number", "N/A"))}
{metric_card("Nginx Status", nginx_status, "good" if nginx_status == "ACTIVE" else "bad")}
{metric_card("Website HTTP", http_status, "good" if http_status == "200" else "bad")}
{metric_card("RAM Usage", str(memory.get("used_percent", "N/A")) + "%")}
{metric_card("Disk Usage", str(ec2.get("disk_root_used_percent", "N/A")) + "%")}
</div>

<div class="panels">
{line_chart("EC2 Memory Usage History", memory_values, "#38bdf8")}
{line_chart("EC2 Disk Usage History", disk_values, "#a78bfa")}
</div>

<section class="panel">
<h2>Jenkins Build History</h2>
<table>
<tr><th>Build</th><th>Status</th><th>Duration</th><th>Report</th></tr>
{build_rows}
</table>
</section>

<section class="panel">
<h2>EC2 Infrastructure Details</h2>
<table>
<tr><td>Target Host</td><td>{safe(ec2.get("target_host", "N/A"))}</td></tr>
<tr><td>Hostname</td><td>{safe(ec2.get("hostname", "N/A"))}</td></tr>
<tr><td>Uptime</td><td>{safe(ec2.get("uptime", "N/A"))}</td></tr>
<tr><td>Load Average</td><td>{safe(ec2.get("load_average_1_5_15", "N/A"))}</td></tr>
<tr><td>Available RAM</td><td>{safe(memory.get("available_mb", "N/A"))} MB</td></tr>
<tr><td>EC2 Report</td><td>{safe(ec2_file)}</td></tr>
</table>
</section>

<section class="panel">
<h2>Monitoring Alerts</h2>
<ul>{alert_html}</ul>
</section>

<section class="panel">
<h2>AI Intelligent Remediation</h2>
<table>
<tr><td>Root Cause</td><td>{safe(recommendation.get("root_cause", "N/A"))}</td></tr>
<tr><td>Severity</td><td>{safe(recommendation.get("severity", "N/A"))}</td></tr>
<tr><td>Recommended Action</td><td>{safe(recommendation.get("recommended_action", "N/A"))}</td></tr>
<tr><td>Reason</td><td>{safe(recommendation.get("reason", "N/A"))}</td></tr>
<tr><td>Confidence</td><td>{safe(recommendation.get("confidence", "N/A"))}</td></tr>
<tr><td>Human Approval Required</td><td>{safe(recommendation.get("human_approval_required", "N/A"))}</td></tr>
<tr><td>Execution Status</td><td>{safe(ai.get("execution_status", "N/A"))}</td></tr>
<tr><td>Evidence</td><td><pre>{safe(chr(10).join(str(x) for x in recommendation.get("evidence", [])))}</pre></td></tr>
<tr><td>AI Report</td><td>{safe(ai_file)}</td></tr>
</table>
</section>

<section class="panel">
<h2>Remediation Approval Tracking</h2>
<table>
<tr><td>Request ID</td><td>{safe(approval.get("request_id", "N/A"))}</td></tr>
<tr><td>Status</td><td>{safe(approval.get("status", "NO REQUEST"))}</td></tr>
<tr><td>Action</td><td>{safe(approval.get("action", "N/A"))}</td></tr>
</table>
</section>

<section class="panel">
<h2>Latest AI Failure Analysis</h2>
<pre>{safe(ai_failure)}</pre>
</section>

<div class="footer">
AI DevOps Agent | Generated from locally stored monitoring reports.
Always verify AI recommendations and require human approval for remediation.
</div>
</div>
</body>
</html>
"""

output_file = OUTPUT_DIR / "dashboard.html"
output_file.write_text(html, encoding="utf-8")

print("Dashboard generated successfully!")
print(f"Dashboard path: {output_file.resolve()}")
