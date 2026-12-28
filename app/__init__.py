
from flask import Flask
from dotenv import load_dotenv

from prometheus_client import (
    Counter,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST
)

load_dotenv()

REQUEST_COUNT = Counter(
    "devops_simulator_requests_total",
    "Total HTTP requests"
)

CPU_USAGE = Gauge(
    "devops_simulator_cpu_usage_percent",
    "Current CPU usage percentage"
)

RAM_USAGE = Gauge(
    "devops_simulator_ram_usage_percent",
    "Current RAM usage percentage"
)


def create_app():
    app = Flask(__name__)

    # ==========================================
    # REGISTER APPLICATION BLUEPRINTS
    # ==========================================

    from app.routes import main
    from app.jenkins_routes import jenkins
    from app.aws_monitor import aws
    from app.kubernetes_monitor import kubernetes_bp

    app.register_blueprint(main)
    app.register_blueprint(jenkins)
    app.register_blueprint(aws)
    app.register_blueprint(kubernetes_bp)

    # ==========================================
    # REQUEST COUNTER
    # ==========================================

    @app.after_request
    def count_requests(response):
        REQUEST_COUNT.inc()
        return response

    # ==========================================
    # PROMETHEUS METRICS ENDPOINT
    # ==========================================

    @app.route("/metrics")
    def metrics():
        from app.routes import system_info

        data = system_info().get_json()

        CPU_USAGE.set(data["cpu_usage"])
        RAM_USAGE.set(data["ram_percent"])

        return generate_latest(), 200, {
            "Content-Type": CONTENT_TYPE_LATEST
        }

    return app
