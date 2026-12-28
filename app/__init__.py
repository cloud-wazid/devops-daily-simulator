
import os

from flask import Flask
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect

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

csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)

    secret_key = os.getenv("SECRET_KEY")

    if not secret_key:
        raise RuntimeError(
            "SECRET_KEY is missing. Add it to your .env file."
        )

    app.config["SECRET_KEY"] = secret_key
    app.config["WTF_CSRF_ENABLED"] = True

    # Enable CSRF protection
    csrf.init_app(app)

    # Register application blueprints
    from app.routes import main
    from app.jenkins_routes import jenkins
    from app.aws_monitor import aws
    from app.kubernetes_monitor import kubernetes_bp

    app.register_blueprint(main)
    app.register_blueprint(jenkins)
    app.register_blueprint(aws)
    app.register_blueprint(kubernetes_bp)

    @app.after_request
    def count_requests(response):
        REQUEST_COUNT.inc()
        return response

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
