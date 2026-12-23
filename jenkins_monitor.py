import os
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv

# Load configuration
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

JENKINS_URL = os.getenv("JENKINS_URL", "").rstrip("/")
JENKINS_USER = os.getenv("JENKINS_USER")
JENKINS_TOKEN = os.getenv("JENKINS_TOKEN")
JENKINS_JOB = os.getenv("JENKINS_JOB", "Demo-Deployment")

REPORT_DIR = BASE_DIR / "reports"
LOG_DIR = BASE_DIR / "logs"

REPORT_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    filename=LOG_DIR / "agent.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

session = requests.Session()
session.auth = HTTPBasicAuth(JENKINS_USER, JENKINS_TOKEN)
session.headers.update({"Accept": "application/json"})


def get_jenkins_data():
    if not all([JENKINS_URL, JENKINS_USER, JENKINS_TOKEN]):
        raise ValueError("Missing Jenkins configuration in .env")

    url = (
        f"{JENKINS_URL}/job/{JENKINS_JOB}/lastBuild/api/json"
        "?tree=number,result,timestamp,duration,url,building"
    )

    response = session.get(url, timeout=20)
    response.raise_for_status()
    return response.json()


def get_console_log(build_url):
    response = session.get(
        f"{build_url.rstrip('/')}/consoleText",
        timeout=30
    )
    response.raise_for_status()
    return response.text[-12000:]


def main():
    try:
        build = get_jenkins_data()

        result = build.get("result") or (
            "BUILDING" if build.get("building") else "UNKNOWN"
        )

        report = {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "job": JENKINS_JOB,
            "build_number": build.get("number"),
            "build_status": result,
            "building": build.get("building"),
            "duration_seconds": round(
                build.get("duration", 0) / 1000, 2
            ),
            "build_url": build.get("url"),
            "failure_log": None
        }

        if result == "FAILURE":
            report["failure_log"] = get_console_log(build["url"])
            logging.error(
                "Build #%s failed",
                build.get("number")
            )
        else:
            logging.info(
                "Build #%s status: %s",
                build.get("number"),
                result
            )

        filename = (
            f"jenkins_report_"
            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )

        report_path = REPORT_DIR / filename

        with report_path.open("w", encoding="utf-8") as file:
            json.dump(report, file, indent=4)

        print(json.dumps(report, indent=4))
        print(f"\nReport saved: {report_path}")

    except requests.RequestException as error:
        logging.exception("Jenkins API connection failed")
        print(f"Jenkins API error: {error}")
        raise SystemExit(1)

    except Exception as error:
        logging.exception("Agent error")
        print(f"Agent error: {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
