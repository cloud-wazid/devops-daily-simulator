
import os
import requests

from flask import Blueprint, jsonify
from requests.auth import HTTPBasicAuth

jenkins = Blueprint("jenkins", __name__)


def get_jenkins_session():
    url = os.getenv("JENKINS_URL", "").rstrip("/")
    username = os.getenv("JENKINS_USER", "")
    token = os.getenv("JENKINS_API_TOKEN", "")

    if not all([url, username, token]):
        raise ValueError("Jenkins configuration is incomplete.")

    session = requests.Session()
    session.auth = HTTPBasicAuth(username, token)
    session.headers.update({
        "Accept": "application/json"
    })

    return url, session


@jenkins.route("/api/jenkins/connection")
def jenkins_connection():
    try:
        url, session = get_jenkins_session()

        response = session.get(
            f"{url}/whoAmI/api/json",
            timeout=10
        )
        response.raise_for_status()

        identity = response.json()

        if identity.get("anonymous"):
            return jsonify({
                "success": False,
                "message": "Jenkins authenticated as anonymous."
            }), 401

        return jsonify({
            "success": True,
            "message": "Jenkins connected successfully",
            "username": identity.get("name"),
            "authenticated": identity.get("authenticated")
        })

    except requests.RequestException as error:
        return jsonify({
            "success": False,
            "message": f"Jenkins request failed: {error}"
        }), 502

    except ValueError as error:
        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


@jenkins.route("/api/jenkins/jobs")
def jenkins_jobs():
    try:
        url, session = get_jenkins_session()

        response = session.get(
            f"{url}/api/json",
            params={"tree": "jobs[name,color,url]"},
            timeout=10
        )
        response.raise_for_status()

        jobs = []

        for job in response.json().get("jobs", []):
            color = job.get("color", "notbuilt")

            jobs.append({
                "name": job.get("name"),
                "url": job.get("url"),
                "color": color,
                "status": (
                    "Running" if color.endswith("_anime")
                    else "Success" if color == "blue"
                    else "Failed" if color == "red"
                    else "Not built" if color == "notbuilt"
                    else "Unstable" if color == "yellow"
                    else "Unknown"
                )
            })

        return jsonify({
            "success": True,
            "total_jobs": len(jobs),
            "jobs": jobs
        })

    except requests.RequestException as error:
        return jsonify({
            "success": False,
            "message": f"Jenkins request failed: {error}"
        }), 502
