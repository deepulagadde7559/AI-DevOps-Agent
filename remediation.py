
import os
import sys
import argparse
import subprocess
import logging

from dotenv import load_dotenv

load_dotenv()

TARGET_HOST = os.getenv("TARGET_HOST")
TARGET_USER = os.getenv("REMEDIATION_USER", "ai-remediator")
SSH_KEY_PATH = os.path.expanduser(
    os.getenv("SSH_KEY_PATH", "~/.ssh/ai_devops_monitor")
)

LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    filename=f"{LOG_DIR}/remediation.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

ALLOWED_ACTIONS = {
    "nginx_restart": [
        "sudo", "-n", "/usr/bin/systemctl",
        "restart", "nginx"
    ]
}


def run_ssh(remote_command):
    command = [
        "ssh",
        "-i", SSH_KEY_PATH,
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=10",
        f"{TARGET_USER}@{TARGET_HOST}",
        remote_command
    ]

    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=30
    )


def check_nginx():
    result = run_ssh(
        "systemctl is-active nginx"
    )

    print("Nginx status:", result.stdout.strip() or result.stderr.strip())

    return result.returncode == 0


def nginx_restart(dry_run=False):
    print("\nAction: Restart Nginx")
    print("Target:", TARGET_HOST)

    if dry_run:
        print("\nDRY RUN: No changes made.")
        print("Would execute the predefined Nginx restart action.")
        return

    if not check_nginx():
        print("Nginx is not active or status check failed.")

    print("\nApproval required before restarting Nginx.")
    approval = input("Type YES to approve: ").strip().upper()

    if approval != "YES":
        print("Action cancelled. No changes made.")
        logging.info("Nginx restart rejected by user.")
        return

    try:
        result = run_ssh(
            "sudo -n /usr/bin/systemctl restart nginx"
        )

        if result.returncode != 0:
            print("Restart failed:")
            print(result.stderr.strip())
            logging.error("Nginx restart failed: %s", result.stderr.strip())
            return

        verify = check_nginx()

        if verify:
            print("\nSUCCESS: Nginx is active after restart.")
            logging.info("Nginx restart successful.")
        else:
            print("\nWARNING: Restart command completed but Nginx is not active.")
            logging.warning("Nginx verification failed.")

    except subprocess.TimeoutExpired:
        print("ERROR: SSH operation timed out.")
        logging.error("Nginx restart timed out.")

    except Exception as error:
        print("ERROR:", error)
        logging.exception("Unexpected remediation error.")


def main():
    parser = argparse.ArgumentParser(
        description="AI DevOps Agent - Safe Remediation"
    )

    parser.add_argument(
        "--action",
        choices=ALLOWED_ACTIONS.keys(),
        required=True
    )

    parser.add_argument(
        "--dry-run",
        action="store_true"
    )

    args = parser.parse_args()

    if not TARGET_HOST:
        print("ERROR: TARGET_HOST is missing in .env")
        sys.exit(1)

    if not os.path.isfile(SSH_KEY_PATH):
        print("ERROR: SSH private key not found.")
        sys.exit(1)

    if args.action == "nginx_restart":
        nginx_restart(args.dry_run)


if __name__ == "__main__":
    main()
