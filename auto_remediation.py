import os
import json
import glob
import argparse
import logging
import subprocess
import re
import uuid
import sys

from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

load_dotenv()

TARGET_HOST = os.getenv("TARGET_HOST")
TARGET_USER = os.getenv("REMEDIATION_USER", "ai-remediator")
SSH_KEY_PATH = os.path.expanduser(
    os.getenv("SSH_KEY_PATH", "~/.ssh/ai_devops_monitor")
)

REPORT_DIR = "reports"
LOG_DIR = "logs"
PENDING_DIR = "reports/remediation_pending"
MAX_REPORT_AGE_MINUTES = 30
REQUEST_EXPIRY_MINUTES = 60

os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(PENDING_DIR, exist_ok=True)

logging.basicConfig(
    filename=f"{LOG_DIR}/remediation.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def latest_ec2_report():
    files = glob.glob(f"{REPORT_DIR}/ec2_report_*.json")

    if not files:
        raise FileNotFoundError("No EC2 monitoring report found.")

    return max(files, key=os.path.getmtime)


def load_report():
    report_file = latest_ec2_report()

    with open(report_file, "r") as file:
        report = json.load(file)

    checked_at = datetime.fromisoformat(report["checked_at"])

    if checked_at.tzinfo is None:
        raise ValueError("Report timestamp has no timezone.")

    age = datetime.now(timezone.utc) - checked_at.astimezone(timezone.utc)

    if age > timedelta(minutes=MAX_REPORT_AGE_MINUTES):
        raise ValueError(
            f"EC2 report is too old: {age}. Run ec2_monitor.py first."
        )

    if report.get("target_host") != TARGET_HOST:
        raise ValueError("Report target does not match configured TARGET_HOST.")

    return report, report_file


def run_remote(command):
    ssh_command = [
        "ssh",
        "-i", SSH_KEY_PATH,
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=10",
        f"{TARGET_USER}@{TARGET_HOST}",
        command
    ]

    return subprocess.run(
        ssh_command,
        capture_output=True,
        text=True,
        timeout=30
    )


def get_live_nginx_status():
    result = run_remote("systemctl is-active nginx")

    if result.returncode not in (0, 3):
        raise RuntimeError(
            result.stderr.strip() or "Unable to check live Nginx status."
        )

    return result.stdout.strip().lower()


def restart_nginx():
    print("Restarting Nginx on", TARGET_HOST)

    result = run_remote(
        "sudo -n /usr/bin/systemctl restart nginx"
    )

    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "Nginx restart failed.")

    status = get_live_nginx_status()

    if status != "active":
        raise RuntimeError(
            f"Nginx restart verification failed. Status: {status}"
        )

    print("SUCCESS: Nginx is active after restart.")
    logging.info("Nginx restart successful on %s", TARGET_HOST)


def create_approval_request(report_file):
    live_status = get_live_nginx_status()

    print("Live Nginx Status:", live_status)

    if live_status == "active":
        print("Nginx is currently active. No restart required.")
        logging.info("No remediation required; live Nginx is active.")
        return

    request_id = uuid.uuid4().hex[:12]

    request = {
        "request_id": request_id,
        "target_host": TARGET_HOST,
        "action": "nginx_restart",
        "report_file": report_file,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "PENDING"
    }

    path = os.path.join(PENDING_DIR, f"{request_id}.json")

    with open(path, "w") as file:
        json.dump(request, file, indent=4)

    print("\nAPPROVAL REQUIRED")
    print("Request ID:", request_id)
    print("Target:", TARGET_HOST)
    print("Action: Restart Nginx")
    print("\nTo approve:")
    print(f"python auto_remediation.py --approve {request_id}")
    print("\nTo reject:")
    print(f"python auto_remediation.py --reject {request_id}")

    logging.warning("Nginx approval request created: %s", request_id)
    print("\nSending approval notification email...")

    email_script = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "email_notifier.py"
    )

    try:
        result = subprocess.run(
            [
                sys.executable,
                email_script,
                "approval",
                path
            ],
            check=False
        )

        if result.returncode == 0:
            print("Approval notification email sent.")
        else:
            print(
                "WARNING: Approval email failed. "
                "Request is still pending."
            )

    except Exception as error:
        print("WARNING: Email notification error:", error)
def load_request(request_id):
    if not re.fullmatch(r"[a-f0-9]{12}", request_id):
        raise ValueError("Invalid request ID.")

    path = os.path.join(PENDING_DIR, f"{request_id}.json")

    if not os.path.isfile(path):
        raise FileNotFoundError("Approval request not found.")

    with open(path) as file:
        request = json.load(file)

    if request.get("status") != "PENDING":
        raise ValueError("This request is no longer pending.")

    created_at = datetime.fromisoformat(request["created_at"])

    if datetime.now(timezone.utc) - created_at > timedelta(
        minutes=REQUEST_EXPIRY_MINUTES
    ):
        request["status"] = "EXPIRED"
        with open(path, "w") as file:
            json.dump(request, file, indent=4)
        raise ValueError("Approval request expired.")

    if request.get("target_host") != TARGET_HOST:
        raise ValueError("Request target does not match TARGET_HOST.")

    return request, path


def approve_request(request_id):
    request, path = load_request(request_id)

    print("Approval Request:", request_id)
    print("Target:", TARGET_HOST)
    print("Action:", request["action"])

    live_status = get_live_nginx_status()
    print("Current live Nginx status:", live_status)

    if live_status == "active":
        print("Nginx is already active. Restart skipped.")
        request["status"] = "APPROVED_NO_ACTION"
    else:
        restart_nginx()
        request["status"] = "APPROVED_AND_RESTARTED"

    request["completed_at"] = datetime.now(timezone.utc).isoformat()

    with open(path, "w") as file:
        json.dump(request, file, indent=4)

    logging.info(
        "Approval request %s completed: %s",
        request_id,
        request["status"]
    )


def reject_request(request_id):
    request, path = load_request(request_id)

    request["status"] = "REJECTED"
    request["completed_at"] = datetime.now(timezone.utc).isoformat()

    with open(path, "w") as file:
        json.dump(request, file, indent=4)

    print("Request rejected. No changes made.")
    logging.info("Nginx approval request rejected: %s", request_id)


def main():
    parser = argparse.ArgumentParser(
        description="AI DevOps Agent - Safe Nginx Remediation"
    )

    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--scheduled", action="store_true")
    parser.add_argument("--approve")
    parser.add_argument("--reject")

    args = parser.parse_args()

    if sum(bool(x) for x in (
        args.dry_run, args.scheduled, args.approve, args.reject
    )) > 1:
        parser.error("Use only one operation at a time.")

    if not TARGET_HOST:
        raise SystemExit("TARGET_HOST missing in .env")

    if not os.path.isfile(SSH_KEY_PATH):
        raise SystemExit("SSH private key not found.")

    try:
        if args.approve:
            approve_request(args.approve)
            return

        if args.reject:
            reject_request(args.reject)
            return

        report, report_file = load_report()

        nginx_status = str(
            report.get("nginx_status", "unknown")
        ).strip().lower()

        http_status = report.get("website_http_status", "unknown")

        print("EC2 Report:", report_file)
        print("Nginx Status:", nginx_status)
        print("Website HTTP Status:", http_status)

        if args.dry_run:
            print("DRY RUN: No changes made.")
            return

        elif args.scheduled:
            process_ai_recommendation(report_file)
            return

        elif nginx_status == "active":
            print("\nHEALTHY: Nginx is running. No remediation needed.")
            if str(http_status) != "200":
                print("WARNING: Website HTTP status is not 200.")
            return

        else:
            print("\nALERT: Nginx is not active.")
            logging.warning("Nginx inactive detected in EC2 report.")

            approval = input(
                "\nType YES to approve Nginx restart: "
            ).strip().upper()

            if approval == "YES":
                live_status = get_live_nginx_status()

                if live_status == "active":
                    print("Nginx is already active. Restart skipped.")
                else:
                    restart_nginx()
            else:
                print("Recovery cancelled. No changes made.")
                logging.info("Nginx recovery rejected by user.")

    except Exception as error:
        print("ERROR:", error)
        logging.exception("Auto-remediation check failed.")
        raise SystemExit(1)





def load_ai_recommendation():
    files = glob.glob("reports/ai_remediation_*.json")

    if not files:
        raise FileNotFoundError(
            "No AI remediation report found. Run ai_remediation_analyzer.py first."
        )

    latest_file = max(files, key=os.path.getmtime)

    with open(latest_file, "r") as file:
        data = json.load(file)

    if data.get("target_host") != TARGET_HOST:
        raise ValueError("AI report target does not match TARGET_HOST.")

    recommendation = data.get("recommendation", {})

    action = recommendation.get("recommended_action")

    if action not in {"none", "investigate", "nginx_restart"}:
        raise ValueError("Unsupported AI remediation recommendation.")

    if recommendation.get("human_approval_required") is not True:
        raise ValueError("Human approval requirement is missing.")

    return recommendation, latest_file


def process_ai_recommendation(report_file):
    recommendation, ai_file = load_ai_recommendation()

    action = recommendation["recommended_action"]

    print("\n========== AI DECISION ==========")
    print("AI Report:", ai_file)
    print("Recommended Action:", action)
    print("Severity:", recommendation.get("severity"))
    print("Reason:", recommendation.get("reason"))

    if action == "none":
        print("\nAI Decision: System healthy. No remediation required.")
        logging.info("AI recommendation: NONE. No remediation required.")
        return

    if action == "investigate":
        print("\nAI Decision: Manual investigation required.")
        logging.warning("AI recommendation: INVESTIGATE. No automatic action.")
        return

    if action == "nginx_restart":
        print("\nAI Decision: Nginx restart approval required.")
        create_approval_request(report_file)
        return


if __name__ == "__main__":
    main()
