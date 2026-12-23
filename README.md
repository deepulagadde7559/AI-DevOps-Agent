# AI DevOps Agent – Intelligent CI/CD Monitoring and Remediation

## Project Overview

AI DevOps Agent is an automation and monitoring solution designed to monitor Jenkins CI/CD pipelines and AWS EC2 infrastructure.

It uses Python, Shell Scripting, Jenkins REST API, SSH, and a locally hosted Ollama language model to analyze pipeline failures and infrastructure health.

The system generates automated reports, provides AI-based remediation recommendations, supports human-approved Nginx remediation, and sends scheduled email notifications.

## Architecture

```mermaid
flowchart TB
    DEV[Developer] --> GH[GitHub Repository]
    GH -->|Webhook| J[Jenkins EC2]
    J -->|Deployment| WEB[Target EC2 - Nginx]

    subgraph AI[AI DevOps Agent EC2]
        CRON[Cron Scheduler]
        JM[Jenkins Monitor]
        EM[EC2 Monitor]
        O[Ollama - Qwen 2.5 0.5B]
        FA[AI Failure Analyzer]
        RA[AI Remediation Analyzer]
        SAFE[Safe Remediation]
        R[Reports Generator]
        D[HTML Dashboard]
        E[Email Notifier]
    end

    CRON --> JM
    CRON --> EM
    JM --> FA
    EM --> RA
    FA --> O
    RA --> O
    RA --> SAFE
    SAFE -->|Human Approval| WEB
    JM --> R
    EM --> R
    R --> D
    R --> E
```

## Technologies Used

- AWS EC2
- Ubuntu Linux
- Jenkins
- Git and GitHub
- Python
- Bash Shell Scripting
- Ollama
- Qwen 2.5 0.5B
- Nginx
- SSH
- REST API
- HTML and CSS
- Cron
- SMTP Email

## Key Features

### 1. Jenkins Monitoring
- Retrieves Jenkins job and build information through REST API.
- Monitors build status.
- Collects console logs when a build fails.
- Generates JSON reports.

### 2. EC2 Infrastructure Monitoring
- Monitors target EC2 through SSH.
- Checks server uptime and load average.
- Monitors memory and disk usage.
- Checks Nginx service status.
- Verifies website HTTP response.
- Detects infrastructure alerts.

### 3. AI-Based Failure Analysis
- Uses local Ollama LLM.
- Analyzes Jenkins failure logs.
- Generates failure summaries and troubleshooting recommendations.
- Saves analysis reports.

### 4. Safe Auto-Remediation
- Detects Nginx service failures.
- Uses an allowlisted restart command.
- Requires explicit human approval.
- Records remediation activity in logs.
- Supports dry-run, approve, and reject workflows.

### 5. AI-Based Intelligent Remediation
- Analyzes EC2 monitoring reports.
- Identifies potential infrastructure issues.
- Generates root-cause and remediation recommendations.
- Validates recommended actions.
- Requires human approval before executing remediation.

### 6. Automated Reporting and Dashboard
- Generates daily JSON reports.
- Generates weekly PDF reports.
- Creates an HTML monitoring dashboard.
- Displays Jenkins build history and infrastructure health.
- Shows AI remediation recommendations and approval status.

### 7. Email Notifications and Scheduling
- Sends daily monitoring emails.
- Sends weekly PDF reports.
- Sends AI remediation notifications.
- Sends human approval requests.
- Uses Cron for scheduled execution.

## Project Workflow

1. Developer pushes source code to GitHub.
2. GitHub webhook triggers Jenkins.
3. Jenkins deploys the website to the target EC2.
4. AI DevOps Agent monitors Jenkins and EC2.
5. AI analyzes Jenkins failures and infrastructure reports.
6. Remediation recommendations are generated.
7. Human approval is requested for Nginx restart.
8. Approved remediation is executed through restricted SSH permissions.
9. Reports and dashboard are generated.
10. Email notifications are delivered.

## Project Directory Structure

```text
ai-devops-agent/
├── ai_failure_analyzer.py
├── ai_remediation_analyzer.py
├── auto_remediation.py
├── remediation.py
├── jenkins_monitor.py
├── ec2_monitor.py
├── dashboard_generator.py
├── email_notifier.py
├── weekly_report.py
├── daily_automation.sh
├── weekly_automation.sh
├── requirements.txt
├── .env
├── .gitignore
├── reports/
├── logs/
├── backups/
└── venv/
```

## Installation

Clone or create the project directory and install dependencies:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Install and configure Ollama separately, then download the configured model:

```bash
ollama pull qwen2.5:0.5b
```

Configure environment variables in `.env`. Do not commit credentials, API tokens, SSH private keys, or email passwords.

## Execution

Run Jenkins monitoring:

```bash
python jenkins_monitor.py
```

Run EC2 monitoring:

```bash
python ec2_monitor.py
```

Run AI failure analysis:

```bash
python ai_failure_analyzer.py
```

Run AI remediation analysis:

```bash
python ai_remediation_analyzer.py
```

Run safe remediation in dry-run mode:

```bash
python auto_remediation.py --dry-run
```

Run the daily automation:

```bash
bash daily_automation.sh
```

Run weekly reporting:

```bash
bash weekly_automation.sh
```

## Security

- Credentials are stored in `.env`.
- `.env` is excluded from version control.
- SSH is used for remote monitoring.
- A restricted remediation account is used for Nginx restart.
- Sudo permissions are limited to the required restart command.
- Human approval is required before remediation.
- AI recommendations are validated against an allowlist.
- Remediation activity is logged.

## Testing and Validation

The project was tested with:

- Successful Jenkins build monitoring.
- EC2 health checks.
- Nginx service monitoring.
- Website HTTP response verification.
- AI failure analysis.
- AI remediation recommendations.
- Human-approved Nginx restart.
- Rejected remediation requests.
- Dashboard generation.
- Daily and weekly report generation.
- Email notification delivery.

A full manual daily automation run completed with all reported exit codes equal to zero.

Cron scheduling was configured for daily and weekly automation. Actual unattended scheduled execution should be verified from subsequent cron logs.

## Future Enhancements

- AWS CloudWatch integration.
- Docker and Kubernetes monitoring.
- More detailed historical metrics.
- Improved AI evaluation and recommendation accuracy.
- Additional infrastructure remediation actions with strict approval controls.
- Enhanced dashboard analytics.

## Project Outcome

Developed an AI-assisted DevOps monitoring and automation solution integrating Jenkins, AWS EC2, Python, Shell Scripting, Ollama, and Nginx.

The project demonstrates practical skills in CI/CD monitoring, infrastructure health checks, AI-assisted troubleshooting, controlled remediation, scheduled automation, and reporting.

**Note:** This is a portfolio and learning project. AI recommendations are advisory, and remediation is restricted by explicit approval and command allowlisting.
