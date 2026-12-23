
#!/bin/bash

PROJECT_DIR="/home/ubuntu/ai-devops-agent"
VENV="$PROJECT_DIR/venv/bin/python"

cd "$PROJECT_DIR" || exit 1

echo "========================================"
echo "Daily AI DevOps Automation Started"
date
echo "========================================"

# 1. Jenkins monitoring
echo "[1] Jenkins Monitoring"
"$VENV" jenkins_monitor.py
JENKINS_EXIT=$?

# 2. EC2 monitoring
echo "[2] EC2 Monitoring"
"$VENV" ec2_monitor.py
EC2_EXIT=$?

# 3. AI Remediation Analysis
echo "[3] AI Remediation Analysis"

AI_REMEDIATION_EXIT=1
AI_EMAIL_EXIT=0
REMEDIATION_EXIT=0

if [ "$EC2_EXIT" -eq 0 ]; then
    "$VENV" ai_remediation_analyzer.py
    AI_REMEDIATION_EXIT=$?

    if [ "$AI_REMEDIATION_EXIT" -eq 0 ]; then

        # 3A. AI Remediation Email Notification
        echo "[3A] AI Remediation Email Notification"

        "$VENV" email_notifier.py ai-remediation
        AI_EMAIL_EXIT=$?

        if [ "$AI_EMAIL_EXIT" -ne 0 ]; then
            echo "WARNING: AI remediation email failed."
        fi

        # 4. AI-based Safe Auto-Remediation
        echo "[4] AI-based Safe Auto-Remediation"

        "$VENV" auto_remediation.py --scheduled
        REMEDIATION_EXIT=$?

    else
        echo "Skipping remediation: AI analysis failed."
        REMEDIATION_EXIT=1
        AI_EMAIL_EXIT=1
    fi

else
    echo "Skipping AI remediation: EC2 monitoring failed."
    REMEDIATION_EXIT=1
    AI_EMAIL_EXIT=1
fi

# 4. AI Failure Analysis
echo "[4] AI Failure Analysis"
"$VENV" ai_failure_analyzer.py
AI_EXIT=$?

if [ "$JENKINS_EXIT" -eq 0 ]; then
    LATEST_STATUS=$("$VENV" -c '
import json
from pathlib import Path

files = sorted(
    Path("reports").glob("jenkins_report_*.json"),
    key=lambda p: p.stat().st_mtime,
    reverse=True
)

print(json.loads(files[0].read_text()).get("build_status", "UNKNOWN")
      if files else "UNKNOWN")
')

    if [ "$LATEST_STATUS" = "FAILURE" ]; then
        "$VENV" email_notifier.py failure
    fi
fi

# 5. HTML dashboard
echo "[5] Dashboard Generation"
"$VENV" dashboard_generator.py
DASHBOARD_EXIT=$?

# 6. Daily email notification
echo "[6] Daily Email Notification"
"$VENV" email_notifier.py daily
EMAIL_EXIT=$?

echo "========================================"
echo "Daily Automation Summary"
echo "Jenkins exit code: $JENKINS_EXIT"
echo "EC2 exit code: $EC2_EXIT"
echo "AI Failure Analysis exit code: $AI_EXIT"
echo "AI Remediation exit code: $AI_REMEDIATION_EXIT"
echo "AI Email exit code: $AI_EMAIL_EXIT"
echo "Remediation exit code: $REMEDIATION_EXIT"
echo "Dashboard exit code: $DASHBOARD_EXIT"
echo "Daily Email exit code: $EMAIL_EXIT"
date
echo "========================================"

if [ "$JENKINS_EXIT" -ne 0 ] || \
   [ "$EC2_EXIT" -ne 0 ] || \
   [ "$AI_REMEDIATION_EXIT" -ne 0 ] || \
   [ "$AI_EMAIL_EXIT" -ne 0 ] || \
   [ "$REMEDIATION_EXIT" -ne 0 ] || \
   [ "$DASHBOARD_EXIT" -ne 0 ]; then
    exit 1
fi

exit 0
