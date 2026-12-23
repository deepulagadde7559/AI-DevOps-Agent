
#!/bin/bash

PROJECT_DIR="/home/ubuntu/ai-devops-agent"
VENV="$PROJECT_DIR/venv/bin/python"

cd "$PROJECT_DIR" || exit 1

echo "========================================"
echo "Weekly PDF Automation Started"
date
echo "========================================"

"$VENV" weekly_report.py
PDF_EXIT=$?

# Send weekly PDF email
"$VENV" email_notifier.py weekly
EMAIL_EXIT=$?

echo "Email exit code: $EMAIL_EXIT"

if [ "$PDF_EXIT" -ne 0 ] || [ "$EMAIL_EXIT" -ne 0 ]; then
    exit 1
fi
echo "Weekly PDF exit code: $PDF_EXIT"
echo "Completed:"
date
echo "========================================"

exit "$PDF_EXIT"
