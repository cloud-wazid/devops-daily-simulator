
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
    session.headers.update({"Accept": "application/json"})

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
            "message": str(error)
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
                "status": get_job_status(color)
            })

        return jsonify({
            "success": True,
            "total_jobs": len(jobs),
            "jobs": jobs
        })

    except requests.RequestException as error:
        return jsonify({
            "success": False,
            "message": str(error)
        }), 502


def get_job_status(color):
    if color.endswith("_anime"):
        return "Running"
    if color == "blue":
        return "Success"
    if color == "red":
        return "Failed"
    if color == "yellow":
        return "Unstable"
    if color == "notbuilt":
        return "Not built"
    return "Unknown"


@jenkins.route("/api/jenkins/stats")
def jenkins_stats():
    try:
        url, session = get_jenkins_session()

        response = session.get(
            f"{url}/api/json",
            params={
                "tree": "jobs[name,color,lastBuild[number,result,timestamp,duration]]"
            },
            timeout=15
        )
        response.raise_for_status()

        jobs = response.json().get("jobs", [])

        stats = {
            "total_jobs": len(jobs),
            "successful_jobs": 0,
            "failed_jobs": 0,
            "running_jobs": 0,
            "unstable_jobs": 0,
            "not_built_jobs": 0
        }

        latest_build = None

        for job in jobs:
            color = job.get("color", "notbuilt")
            status = get_job_status(color)

            if status == "Success":
                stats["successful_jobs"] += 1
            elif status == "Failed":
                stats["failed_jobs"] += 1
            elif status == "Running":
                stats["running_jobs"] += 1
            elif status == "Unstable":
                stats["unstable_jobs"] += 1
            elif status == "Not built":
                stats["not_built_jobs"] += 1

            build = job.get("lastBuild")

            if build:
                build_info = {
                    "job_name": job.get("name"),
                    "number": build.get("number"),
                    "result": build.get("result") or (
                        "RUNNING" if color.endswith("_anime")
                        else "UNKNOWN"
                    ),
                    "timestamp": build.get("timestamp"),
                    "duration": build.get("duration")
                }

                if (
                    latest_build is None
                    or (build_info["timestamp"] or 0)
                    > (latest_build["timestamp"] or 0)
                ):
                    latest_build = build_info

        return jsonify({
            "success": True,
            "stats": stats,
            "latest_build": latest_build
        })

    except requests.RequestException as error:
        return jsonify({
            "success": False,
            "message": str(error)
        }), 502

    except ValueError as error:
        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


@jenkins.route("/api/jenkins/build-history/<path:job_name>")
def jenkins_build_history(job_name):
    try:
        url, session = get_jenkins_session()

        from urllib.parse import quote
        encoded_name = quote(job_name, safe="")

        response = session.get(
            f"{url}/job/{encoded_name}/api/json",
            params={
                "tree": "builds[number,result,timestamp,duration]",
                "depth": 1
            },
            timeout=15
        )
        response.raise_for_status()

        builds = response.json().get("builds", [])

        return jsonify({
            "success": True,
            "job_name": job_name,
            "total_builds": len(builds),
            "builds": builds[:10]
        })

    except requests.RequestException as error:
        return jsonify({
            "success": False,
            "message": str(error)
        }), 502
