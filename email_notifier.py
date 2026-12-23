
import os
import sys
import smtplib
from pathlib import Path
from datetime import datetime
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))

SENDER = os.getenv("EMAIL_SENDER")
PASSWORD = os.getenv("EMAIL_PASSWORD")
RECEIVER = os.getenv("EMAIL_RECEIVER")

PROJECT_DIR = Path(__file__).resolve().parent
REPORTS = PROJECT_DIR / "reports"


def send_email(subject, body, attachments=None):
    if not all([SENDER, PASSWORD, RECEIVER]):
        raise ValueError("Email configuration missing in .env")

    message = EmailMessage()
    message["From"] = SENDER
    message["To"] = RECEIVER
    message["Subject"] = subject
    message.set_content(body)

    for file_path in attachments or []:
        file_path = Path(file_path)

        if not file_path.is_file():
            print(f"Attachment not found: {file_path}")
            continue

        message.add_attachment(
            file_path.read_bytes(),
            maintype="application",
            subtype="octet-stream",
            filename=file_path.name
        )

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=30) as smtp:
        smtp.starttls()
        smtp.login(SENDER, PASSWORD)
        smtp.send_message(message)

    print("Email sent successfully!")


def daily_email():
    import json

    jenkins_files = sorted(
        REPORTS.glob("jenkins_report_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    ec2_files = sorted(
        REPORTS.glob("ec2_report_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    if not jenkins_files or not ec2_files:
        raise RuntimeError("Latest Jenkins or EC2 report missing")

    jenkins = json.loads(jenkins_files[0].read_text())
    ec2 = json.loads(ec2_files[0].read_text())

    status = jenkins.get("build_status", "UNKNOWN")
    nginx = ec2.get("nginx_status", "UNKNOWN")
    http = ec2.get("website_http_status", "UNKNOWN")
    memory = ec2.get("memory", {}).get("used_percent", "N/A")
    disk = ec2.get("disk_root_used_percent", "N/A")

    body = f"""
AI DevOps Agent - Daily Monitoring Report

Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}

Jenkins Job: {jenkins.get('job', 'N/A')}
Build Number: {jenkins.get('build_number', 'N/A')}
Build Status: {status}
Build URL: {jenkins.get('build_url', 'N/A')}

Target EC2: {ec2.get('target_host', 'N/A')}
Nginx: {nginx}
Website HTTP: {http}
Memory Usage: {memory}%
Disk Usage: {disk}%

Alerts: {ec2.get('alerts', [])}

This is an automated monitoring email.
"""

    attachments = [
        REPORTS / "dashboard" / "dashboard.html"
    ]

    send_email(
        f"AI DevOps Daily Report - Jenkins {status}",
        body,
        attachments
    )


def failure_email():
    files = sorted(
        REPORTS.glob("ai_failure_analysis_*.md"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    if not files:
        raise RuntimeError("AI failure report not found")

    latest = files[0]
    analysis = latest.read_text(errors="replace")

    send_email(
        "ALERT: Jenkins Build Failure - AI Analysis",
        analysis,
        [latest]
    )


def weekly_email():
    files = sorted(
        (REPORTS / "weekly").glob("weekly_report_*.pdf"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    if not files:
        raise RuntimeError("Weekly PDF report not found")

    latest = files[0]

    send_email(
        "AI DevOps Agent - Weekly PDF Report",
        "Please find attached the weekly AI DevOps monitoring report.",
        [latest]
    )


def ai_remediation_email():
    import json

    files = sorted(
        REPORTS.glob("ai_remediation_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    if not files:
        raise RuntimeError("AI remediation report not found")

    latest = files[0]
    data = json.loads(latest.read_text())

    recommendation = data.get("recommendation", {})

    action = recommendation.get("recommended_action", "UNKNOWN")
    severity = recommendation.get("severity", "UNKNOWN")
    root_cause = recommendation.get("root_cause", "N/A")
    reason = recommendation.get("reason", "N/A")
    confidence = recommendation.get("confidence", "UNKNOWN")
    evidence = recommendation.get("evidence", [])

    body = f"""
AI DevOps Agent - Intelligent Remediation Report

Generated At: {data.get('generated_at', 'N/A')}
Target EC2: {data.get('target_host', 'N/A')}

Root Cause:
{root_cause}

Severity: {severity}
Recommended Action: {action}
Reason: {reason}
AI Confidence: {confidence}

Evidence:
{chr(10).join(str(item) for item in evidence)}

Human Approval Required:
{recommendation.get('human_approval_required', True)}

Execution Status:
{data.get('execution_status', 'NOT_EXECUTED')}

IMPORTANT:
AI only provides recommendations.
No infrastructure action is executed directly by AI.
Human approval is required for remediation.

AI DevOps Agent - Automated Notification
"""

    send_email(
        f"AI Remediation Report - {severity} - {action}",
        body,
        [latest]
    )

def approval_email(request_file):
    import json

    request_path = Path(request_file)

    if not request_path.is_file():
        raise FileNotFoundError(
            f"Approval request not found: {request_path}"
        )

    request = json.loads(request_path.read_text())

    request_id = request.get("request_id", "N/A")
    target_host = request.get("target_host", "N/A")
    action = request.get("action", "N/A")
    created_at = request.get("created_at", "N/A")

    body = f"""
AI DevOps Agent - Remediation Approval Required

An Nginx failure has been detected on your target EC2.

Request ID: {request_id}
Target EC2: {target_host}
Action: {action}
Created At: {created_at}

APPROVE COMMAND:
python auto_remediation.py --approve {request_id}

REJECT COMMAND:
python auto_remediation.py --reject {request_id}

IMPORTANT:
- This request expires after 60 minutes.
- Nginx will restart only after approval.
- The agent will verify Nginx status before restarting.
- No automatic restart will happen without approval.

AI DevOps Agent - Automated Notification
"""

    send_email(
        f"APPROVAL REQUIRED: Nginx Remediation - {request_id}",
        body
    )

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(
            "Usage: python email_notifier.py "
	    "daily|failure|weekly|approval|ai-remediation"
        )
        sys.exit(1)

    action = sys.argv[1]

    if action == "daily" and len(sys.argv) == 2:
        daily_email()

    elif action == "failure" and len(sys.argv) == 2:
        failure_email()

    elif action == "weekly" and len(sys.argv) == 2:
        weekly_email()

    elif action == "approval" and len(sys.argv) == 3:
        approval_email(sys.argv[2])

    elif action == "ai-remediation" and len(sys.argv) == 2:
        ai_remediation_email()

    else:
        print("Invalid arguments")
        sys.exit(1)
