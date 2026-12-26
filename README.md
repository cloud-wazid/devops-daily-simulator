# DevOps Daily Simulator

A Flask dashboard showing Linux system, process, service and Docker information, delivered through a Jenkins CI/CD pipeline with Blue-Green deployment.

## Pipeline
GitHub → Jenkins → Pytest → SonarQube Quality Gate → Docker build → Docker Hub → Blue-Green deploy

## Tech stack
Python, Flask, Jenkins, SonarQube, Docker, Docker Hub, Nginx, PowerShell

## Blue-Green deployment
- The new version starts in the idle container (`sim-blue` or `sim-green`).
- It gets an HTTP health check before receiving traffic.
- Nginx then switches traffic on port 8090. If the check fails, traffic stays on the old version.
- The pipeline has a `rollback` action that switches back to the previous container.

## Run locally
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python run.py
```
Open http://localhost:5050

## Run the pipeline
Needs Jenkins on Windows, Docker Desktop and SonarQube.
Build with Parameters → `deploy` or `rollback`.

Note: the dashboard can control containers and has no login, so keep it off public networks. Inside a container it shows the container's own data.
