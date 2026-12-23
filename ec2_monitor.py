import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

TARGET_HOST = os.getenv("TARGET_HOST")
TARGET_USER = os.getenv("TARGET_USER", "ubuntu")
SSH_KEY_PATH = os.getenv("SSH_KEY_PATH")

if not all([TARGET_HOST, TARGET_USER, SSH_KEY_PATH]):
    raise ValueError("TARGET_HOST, TARGET_USER or SSH_KEY_PATH missing in .env")

if not Path(SSH_KEY_PATH).is_file():
    raise FileNotFoundError(f"SSH key not found: {SSH_KEY_PATH}")

# Read-only commands executed on Target Node
remote_command = r"""
echo "HOSTNAME=$(hostname)"
echo "UPTIME=$(uptime -p)"
echo "LOAD=$(awk '{print $1, $2, $3}' /proc/loadavg)"
free -m | awk '/^Mem:/ {printf "MEMORY=%s %s %s\n", $2, $3, $7}'
df -P / | awk 'NR==2 {print "DISK=" $5}'
echo "NGINX=$(systemctl is-active nginx 2>/dev/null || true)"
echo "HTTP=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1/ 2>/dev/null || echo 000)"
"""

ssh_command = [
    "ssh",
    "-i", SSH_KEY_PATH,
    "-o", "BatchMode=yes",
    "-o", "ConnectTimeout=10",
    "-o", "StrictHostKeyChecking=yes",
    f"{TARGET_USER}@{TARGET_HOST}",
    remote_command,
]

checked_at = datetime.now(timezone.utc).isoformat()

try:
    result = subprocess.run(
        ssh_command,
        capture_output=True,
        text=True,
        timeout=20,
        check=True
    )

    metrics = {}
    for line in result.stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            metrics[key] = value.strip()

    memory_parts = metrics.get("MEMORY", "0 0 0").split()
    memory_total = int(memory_parts[0])
    memory_used = int(memory_parts[1])
    memory_available = int(memory_parts[2])

    memory_percent = round(
        (memory_used / memory_total) * 100, 2
    ) if memory_total else 0

    disk_percent = int(metrics.get("DISK", "0%").replace("%", ""))

    report = {
        "checked_at": checked_at,
        "target_host": TARGET_HOST,
        "hostname": metrics.get("HOSTNAME", "unknown"),
        "uptime": metrics.get("UPTIME", "unknown"),
        "load_average_1_5_15": metrics.get("LOAD", "unknown"),
        "memory": {
            "total_mb": memory_total,
            "used_mb": memory_used,
            "available_mb": memory_available,
            "used_percent": memory_percent
        },
        "disk_root_used_percent": disk_percent,
        "nginx_status": metrics.get("NGINX", "unknown"),
        "website_http_status": metrics.get("HTTP", "000"),
        "alerts": []
    }

    if memory_percent >= 85:
        report["alerts"].append("High memory usage")

    if disk_percent >= 80:
        report["alerts"].append("High root disk usage")

    if report["nginx_status"] != "active":
        report["alerts"].append("Nginx is not active")

    if report["website_http_status"] != "200":
        report["alerts"].append("Website HTTP check failed")

except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
    report = {
        "checked_at": checked_at,
        "target_host": TARGET_HOST,
        "status": "SSH_MONITORING_FAILED",
        "error": str(error),
        "alerts": ["Target Node monitoring failed"]
    }

reports_dir = Path("reports")
reports_dir.mkdir(exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
report_file = reports_dir / f"ec2_report_{timestamp}.json"

report_file.write_text(json.dumps(report, indent=4))

print(json.dumps(report, indent=4))
print(f"\nReport saved: {report_file.resolve()}")

