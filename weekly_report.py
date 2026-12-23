
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    KeepTogether
)

REPORTS = Path("reports")
OUTPUT_DIR = REPORTS / "weekly"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

NOW = datetime.now(timezone.utc)
WEEK_AGO = NOW - timedelta(days=7)


def read_json_reports(pattern):
    records = []

    for file in REPORTS.glob(pattern):
        try:
            data = json.loads(file.read_text())
            checked = data.get("checked_at")

            if not checked:
                continue

            timestamp = datetime.fromisoformat(
                checked.replace("Z", "+00:00")
            )

            if WEEK_AGO <= timestamp <= NOW:
                records.append((timestamp, data, file.name))

        except (ValueError, OSError, json.JSONDecodeError):
            continue

    return sorted(records, key=lambda item: item[0])


jenkins_reports = read_json_reports("jenkins_report_*.json")
ec2_reports = read_json_reports("ec2_report_*.json")

ai_reports = []

for file in REPORTS.glob("ai_failure_analysis_*.md"):
    modified = datetime.fromtimestamp(
        file.stat().st_mtime, timezone.utc
    )

    if WEEK_AGO <= modified <= NOW:
        ai_reports.append((modified, file))

ai_reports.sort(key=lambda item: item[0], reverse=True)

pdf_name = f"weekly_report_{NOW.strftime('%Y%m%d_%H%M%S')}.pdf"
pdf_path = OUTPUT_DIR / pdf_name

doc = SimpleDocTemplate(
    str(pdf_path),
    pagesize=A4,
    rightMargin=18 * mm,
    leftMargin=18 * mm,
    topMargin=18 * mm,
    bottomMargin=18 * mm
)

styles = getSampleStyleSheet()

styles.add(ParagraphStyle(
    name="MainTitle",
    parent=styles["Title"],
    fontSize=20,
    leading=25,
    alignment=TA_CENTER,
    textColor=colors.HexColor("#17365D"),
    spaceAfter=12
))

styles.add(ParagraphStyle(
    name="Section",
    parent=styles["Heading2"],
    fontSize=13,
    textColor=colors.HexColor("#17365D"),
    spaceBefore=14,
    spaceAfter=8
))

styles.add(ParagraphStyle(
    name="SmallText",
    parent=styles["BodyText"],
    fontSize=8,
    leading=11
))

styles.add(ParagraphStyle(
    name="ReportText",
    parent=styles["BodyText"],
    fontSize=8,
    leading=12,
    spaceAfter=4
))

story = []

def add_section(title):
    story.append(Paragraph(escape(title), styles["Section"]))


def make_table(data, widths=None):
    table = Table(data, colWidths=widths, repeatRows=1)

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#F1F5F9")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))

    return table


story.append(Paragraph(
    "AI DevOps Agent – Weekly Report",
    styles["MainTitle"]
))

story.append(Paragraph(
    f"Report generated: {NOW.strftime('%Y-%m-%d %H:%M UTC')}",
    styles["Normal"]
))

story.append(Paragraph(
    f"Reporting period: {WEEK_AGO.strftime('%Y-%m-%d')} "
    f"to {NOW.strftime('%Y-%m-%d')} UTC",
    styles["Normal"]
))

story.append(Spacer(1, 12))

# Jenkins summary
add_section("1. Jenkins Build Summary")

success_count = sum(
    str(data.get("build_status", "")).upper() == "SUCCESS"
    for _, data, _ in jenkins_reports
)

failure_count = sum(
    str(data.get("build_status", "")).upper() == "FAILURE"
    for _, data, _ in jenkins_reports
)

jenkins_summary = [
    ["Metric", "Value"],
    ["Total recorded builds", str(len(jenkins_reports))],
    ["Successful builds", str(success_count)],
    ["Failed builds", str(failure_count)]
]

story.append(make_table(
    jenkins_summary,
    [95 * mm, 65 * mm]
))

story.append(Spacer(1, 10))

jenkins_rows = [["Date (UTC)", "Job", "Build", "Status"]]

for timestamp, data, filename in jenkins_reports:
    jenkins_rows.append([
        timestamp.strftime("%Y-%m-%d %H:%M"),
        str(data.get("job", "N/A")),
        str(data.get("build_number", "N/A")),
        str(data.get("build_status", "UNKNOWN"))
    ])

if len(jenkins_rows) == 1:
    jenkins_rows.append(["No reports", "-", "-", "-"])

story.append(make_table(
    jenkins_rows,
    [42 * mm, 45 * mm, 25 * mm, 48 * mm]
))

# EC2 summary
add_section("2. EC2 Monitoring Summary")

ec2_rows = [[
    "Date (UTC)", "Host", "RAM Used", "Disk Used", "Nginx", "HTTP"
]]

for timestamp, data, filename in ec2_reports:
    memory = data.get("memory", {})

    ec2_rows.append([
        timestamp.strftime("%Y-%m-%d %H:%M"),
        str(data.get("target_host", "N/A")),
        str(memory.get("used_percent", "N/A")) + "%",
        str(data.get("disk_root_used_percent", "N/A")) + "%",
        str(data.get("nginx_status", "N/A")),
        str(data.get("website_http_status", "N/A"))
    ])

if len(ec2_rows) == 1:
    ec2_rows.append(["No reports", "-", "-", "-", "-", "-"])

story.append(make_table(
    ec2_rows,
    [34 * mm, 28 * mm, 25 * mm, 25 * mm, 24 * mm, 24 * mm]
))

# Alert summary
add_section("3. Monitoring Alerts")

alert_list = []

for timestamp, data, filename in ec2_reports:
    for alert in data.get("alerts", []):
        alert_list.append(
            f"{timestamp.strftime('%Y-%m-%d %H:%M UTC')}: {alert}"
        )

if alert_list:
    for alert in alert_list:
        story.append(Paragraph(
            "• " + escape(str(alert)),
            styles["ReportText"]
        ))
else:
    story.append(Paragraph(
        "No EC2 alerts were recorded in the available reports.",
        styles["ReportText"]
    ))

# AI analysis summary
add_section("4. AI Failure Analysis Reports")

if ai_reports:
    for timestamp, file in ai_reports:
        story.append(Paragraph(
            escape(f"Report: {file.name}"),
            styles["Heading4"]
        ))

        content = file.read_text(errors="replace")

        # Limit each AI report to keep the PDF manageable
        content = content[:6000]

        for line in content.splitlines():
            line = line.strip()

            if not line:
                continue

            line = re.sub(r"[*#`]", "", line)

            story.append(Paragraph(
                escape(line),
                styles["ReportText"]
            ))

        story.append(Spacer(1, 8))
else:
    story.append(Paragraph(
        "No AI analysis reports found in the last seven days.",
        styles["ReportText"]
    ))

# Data availability note
add_section("5. Report Notes")

story.append(Paragraph(
    "This report uses the Jenkins and EC2 JSON reports available "
    "in the reports directory during the last seven days. "
    "Missing reports are not treated as successful monitoring checks. "
    "AI findings are suggestions and must be verified before "
    "infrastructure changes.",
    styles["ReportText"]
))


def add_page_number(canvas, document):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(
        18 * mm, 10 * mm,
        "AI DevOps Agent – Confidential Monitoring Report"
    )
    canvas.drawRightString(
        A4[0] - 18 * mm, 10 * mm,
        f"Page {document.page}"
    )
    canvas.restoreState()


doc.build(
    story,
    onFirstPage=add_page_number,
    onLaterPages=add_page_number
)

print("Weekly PDF report generated successfully!")
print(f"PDF path: {pdf_path.resolve()}")
print(f"Jenkins reports included: {len(jenkins_reports)}")
print(f"EC2 reports included: {len(ec2_reports)}")
print(f"AI reports included: {len(ai_reports)}")
print(f"Alerts recorded: {len(alert_list)}")
