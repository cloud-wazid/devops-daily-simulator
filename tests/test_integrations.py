
from datetime import datetime, timezone
from types import SimpleNamespace as NS
from unittest.mock import Mock

import pytest
import requests

from app import create_app
import app.aws_monitor as aws_module
import app.jenkins_routes as jenkins_module
import app.kubernetes_monitor as kube_module


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


# ---------------- AWS TESTS ----------------

def test_aws_health_success(client, monkeypatch):
    session = Mock()
    session.client.return_value.get_caller_identity.return_value = {
        "Account": "123456789012",
        "Arn": "test-arn"
    }
    monkeypatch.setattr(aws_module, "get_aws_session", lambda: session)

    response = client.get("/api/aws/health")

    assert response.status_code == 200
    assert response.json["success"] is True
    assert response.json["account"] == "123456789012"


def test_aws_health_connection_error(client, monkeypatch):
    from botocore.exceptions import BotoCoreError

    def fail():
        raise BotoCoreError()

    monkeypatch.setattr(aws_module, "get_aws_session", fail)

    response = client.get("/api/aws/health")
    assert response.status_code == 503
    assert response.json["success"] is False


def test_aws_instances_missing_id(client, monkeypatch):
    monkeypatch.setattr(aws_module, "INSTANCE_ID", None)

    response = client.get("/api/aws/instances")

    assert response.status_code == 400
    assert response.json["success"] is False


def test_aws_instances_success(client, monkeypatch):
    monkeypatch.setattr(aws_module, "INSTANCE_ID", "i-test")

    session = Mock()
    session.client.return_value.describe_instances.return_value = {
        "Reservations": [{
            "Instances": [{
                "InstanceId": "i-test",
                "Tags": [{"Key": "Name", "Value": "test-instance"}],
                "State": {"Name": "running"},
                "InstanceType": "t3.micro",
                "PublicIpAddress": "1.2.3.4",
                "PrivateIpAddress": "10.0.0.1",
                "Placement": {"AvailabilityZone": "ap-south-1a"}
            }]
        }]
    }
    monkeypatch.setattr(aws_module, "get_aws_session", lambda: session)

    response = client.get("/api/aws/instances")

    assert response.status_code == 200
    assert response.json["total_instances"] == 1
    assert response.json["instances"][0]["name"] == "test-instance"


def test_aws_instances_empty_response(client, monkeypatch):
    monkeypatch.setattr(aws_module, "INSTANCE_ID", "i-test")

    session = Mock()
    session.client.return_value.describe_instances.return_value = {
        "Reservations": []
    }
    monkeypatch.setattr(aws_module, "get_aws_session", lambda: session)

    response = client.get("/api/aws/instances")

    assert response.status_code == 200
    assert response.json["total_instances"] == 0


def test_aws_metrics_missing_id(client, monkeypatch):
    monkeypatch.setattr(aws_module, "INSTANCE_ID", None)

    response = client.get("/api/aws/metrics")
    assert response.status_code == 400


def test_aws_metrics_success(client, monkeypatch):
    monkeypatch.setattr(aws_module, "INSTANCE_ID", "i-test")

    now = datetime.now(timezone.utc)

    session = Mock()
    session.client.return_value.get_metric_statistics.return_value = {
        "Datapoints": [
            {"Timestamp": now, "Average": 25.678, "Unit": "Percent"}
        ]
    }
    monkeypatch.setattr(aws_module, "get_aws_session", lambda: session)

    response = client.get("/api/aws/metrics")

    assert response.status_code == 200
    assert response.json["latest_cpu"] == 25.68
    assert len(response.json["datapoints"]) == 1


def test_aws_metrics_empty_datapoints(client, monkeypatch):
    monkeypatch.setattr(aws_module, "INSTANCE_ID", "i-test")

    session = Mock()
    session.client.return_value.get_metric_statistics.return_value = {
        "Datapoints": []
    }
    monkeypatch.setattr(aws_module, "get_aws_session", lambda: session)

    response = client.get("/api/aws/metrics")

    assert response.status_code == 200
    assert response.json["latest_cpu"] is None


# ---------------- JENKINS TESTS ----------------

def fake_response(data):
    response = Mock()
    response.json.return_value = data
    response.raise_for_status.return_value = None
    return response


def fake_jenkins_session(monkeypatch, data):
    session = Mock()
    session.get.return_value = fake_response(data)

    monkeypatch.setattr(
        jenkins_module,
        "get_jenkins_session",
        lambda: ("http://jenkins.test", session)
    )
    return session


def test_jenkins_config_incomplete(monkeypatch):
    monkeypatch.setattr(jenkins_module.os, "getenv", lambda key, default="": "")
    with pytest.raises(ValueError):
        jenkins_module.get_jenkins_session()


def test_jenkins_connection_success(client, monkeypatch):
    fake_jenkins_session(monkeypatch, {
        "name": "admin",
        "authenticated": True,
        "anonymous": False
    })

    response = client.get("/api/jenkins/connection")

    assert response.status_code == 200
    assert response.json["username"] == "admin"


def test_jenkins_connection_anonymous(client, monkeypatch):
    fake_jenkins_session(monkeypatch, {"anonymous": True})

    response = client.get("/api/jenkins/connection")

    assert response.status_code == 401
    assert response.json["success"] is False


def test_jenkins_connection_request_error(client, monkeypatch):
    session = Mock()
    session.get.side_effect = requests.ConnectionError("connection failed")
    monkeypatch.setattr(
        jenkins_module,
        "get_jenkins_session",
        lambda: ("http://jenkins.test", session)
    )

    response = client.get("/api/jenkins/connection")

    assert response.status_code == 502


def test_jenkins_jobs_success(client, monkeypatch):
    fake_jenkins_session(monkeypatch, {
        "jobs": [
            {"name": "job1", "color": "blue", "url": "http://job1"},
            {"name": "job2", "color": "red"},
            {"name": "job3", "color": "blue_anime"},
            {"name": "job4", "color": "yellow"},
            {"name": "job5", "color": "notbuilt"}
        ]
    })

    response = client.get("/api/jenkins/jobs")

    assert response.status_code == 200
    assert response.json["total_jobs"] == 5
    assert response.json["jobs"][0]["status"] == "Success"
    assert response.json["jobs"][1]["status"] == "Failed"
    assert response.json["jobs"][2]["status"] == "Running"
    assert response.json["jobs"][3]["status"] == "Unstable"
    assert response.json["jobs"][4]["status"] == "Not built"


def test_jenkins_job_status_unknown():
    assert jenkins_module.get_job_status("disabled") == "Unknown"


def test_jenkins_jobs_request_error(client, monkeypatch):
    session = Mock()
    session.get.side_effect = requests.ConnectionError("failed")
    monkeypatch.setattr(
        jenkins_module,
        "get_jenkins_session",
        lambda: ("http://jenkins.test", session)
    )

    response = client.get("/api/jenkins/jobs")
    assert response.status_code == 502


def test_jenkins_stats_success(client, monkeypatch):
    fake_jenkins_session(monkeypatch, {
        "jobs": [
            {
                "name": "job1",
                "color": "blue",
                "lastBuild": {
                    "number": 4,
                    "result": "SUCCESS",
                    "timestamp": 200,
                    "duration": 1000
                }
            },
            {
                "name": "job2",
                "color": "red",
                "lastBuild": {
                    "number": 5,
                    "result": "FAILURE",
                    "timestamp": 300,
                    "duration": 2000
                }
            },
            {"name": "job3", "color": "blue_anime"},
            {"name": "job4", "color": "yellow"},
            {"name": "job5", "color": "notbuilt"}
        ]
    })

    response = client.get("/api/jenkins/stats")

    assert response.status_code == 200
    assert response.json["stats"]["total_jobs"] == 5
    assert response.json["stats"]["successful_jobs"] == 1
    assert response.json["stats"]["failed_jobs"] == 1
    assert response.json["stats"]["running_jobs"] == 1
    assert response.json["stats"]["unstable_jobs"] == 1
    assert response.json["stats"]["not_built_jobs"] == 1
    assert response.json["latest_build"]["job_name"] == "job2"


def test_jenkins_stats_request_error(client, monkeypatch):
    session = Mock()
    session.get.side_effect = requests.ConnectionError("failed")
    monkeypatch.setattr(
        jenkins_module,
        "get_jenkins_session",
        lambda: ("http://jenkins.test", session)
    )

    response = client.get("/api/jenkins/stats")
    assert response.status_code == 502


def test_jenkins_stats_incomplete_config(client, monkeypatch):
    monkeypatch.setattr(
        jenkins_module,
        "get_jenkins_session",
        Mock(side_effect=ValueError("configuration incomplete"))
    )

    response = client.get("/api/jenkins/stats")
    assert response.status_code == 500


def test_jenkins_build_history_success(client, monkeypatch):
    fake_jenkins_session(monkeypatch, {
        "builds": [{"number": number} for number in range(15)]
    })

    response = client.get("/api/jenkins/build-history/my-job")

    assert response.status_code == 200
    assert response.json["total_builds"] == 15
    assert len(response.json["builds"]) == 10


def test_jenkins_build_history_request_error(client, monkeypatch):
    session = Mock()
    session.get.side_effect = requests.ConnectionError("failed")
    monkeypatch.setattr(
        jenkins_module,
        "get_jenkins_session",
        lambda: ("http://jenkins.test", session)
    )

    response = client.get("/api/jenkins/build-history/my-job")
    assert response.status_code == 502


# ---------------- KUBERNETES TESTS ----------------

def fake_kube_clients(monkeypatch, core=None, apps=None):
    monkeypatch.setattr(
        kube_module,
        "get_kubernetes_clients",
        lambda: (core or Mock(), apps or Mock())
    )


def test_kubernetes_health_success(client, monkeypatch):
    node = NS(status=NS(conditions=[
        NS(type="Ready", status="True")
    ]))
    core = Mock()
    core.list_node.return_value.items = [node]

    monkeypatch.setattr(
        kube_module,
        "get_kubernetes_clients",
        lambda: (core, Mock())
    )
    monkeypatch.setattr(
        kube_module.client.VersionApi,
        "get_code",
        lambda self: NS(git_version="v1.37.0")
    )

    response = client.get("/api/kubernetes/health")

    assert response.status_code == 200
    assert response.json["ready_nodes"] == 1


def test_kubernetes_nodes_success(client, monkeypatch):
    node = NS(
        metadata=NS(
            name="node1",
            labels={"node-role.kubernetes.io/control-plane": ""}
        ),
        status=NS(
            conditions=[NS(type="Ready", status="True")],
            node_info=NS(
                kubelet_version="v1.37.0",
                operating_system="linux",
                architecture="amd64"
            )
        )
    )
    core = Mock()
    core.list_node.return_value.items = [node]
    fake_kube_clients(monkeypatch, core)

    response = client.get("/api/kubernetes/nodes")

    assert response.status_code == 200
    assert response.json["nodes"][0]["status"] == "Ready"
    assert response.json["nodes"][0]["roles"] == ["control-plane"]


def test_kubernetes_namespaces_success(client, monkeypatch):
    core = Mock()
    core.list_namespace.return_value.items = [
        NS(metadata=NS(name="default"), status=NS(phase="Active"))
    ]
    fake_kube_clients(monkeypatch, core)

    response = client.get("/api/kubernetes/namespaces")

    assert response.status_code == 200
    assert response.json["namespaces"][0]["name"] == "default"


def test_kubernetes_pods_success(client, monkeypatch):
    pod = NS(
        metadata=NS(name="pod1", namespace="default"),
        status=NS(
            phase="Running",
            container_statuses=[
                NS(ready=True, restart_count=2),
                NS(ready=False, restart_count=1)
            ]
        ),
        spec=NS(node_name="node1")
    )
    core = Mock()
    core.list_pod_for_all_namespaces.return_value.items = [pod]
    fake_kube_clients(monkeypatch, core)

    response = client.get("/api/kubernetes/pods")

    assert response.status_code == 200
    assert response.json["pods"][0]["ready"] == "1/2"
    assert response.json["pods"][0]["restarts"] == 3


def test_kubernetes_deployments_success(client, monkeypatch):
    item = NS(
        metadata=NS(name="deployment1", namespace="default"),
        spec=NS(replicas=3),
        status=NS(ready_replicas=2, available_replicas=2)
    )
    apps = Mock()
    apps.list_deployment_for_all_namespaces.return_value.items = [item]
    fake_kube_clients(monkeypatch, apps=apps)

    response = client.get("/api/kubernetes/deployments")

    assert response.status_code == 200
    assert response.json["deployments"][0]["replicas"] == 3


def test_kubernetes_services_success(client, monkeypatch):
    item = NS(
        metadata=NS(name="service1", namespace="default"),
        spec=NS(
            type="ClusterIP",
            cluster_ip="10.0.0.1",
            ports=[NS(port=80, protocol="TCP")]
        )
    )
    core = Mock()
    core.list_service_for_all_namespaces.return_value.items = [item]
    fake_kube_clients(monkeypatch, core)

    response = client.get("/api/kubernetes/services")

    assert response.status_code == 200
    assert response.json["services"][0]["ports"][0]["port"] == 80


def test_kubernetes_api_error(client, monkeypatch):
    core = Mock()
    core.list_node.side_effect = kube_module.ApiException(
        status=403,
        reason="Forbidden"
    )
    fake_kube_clients(monkeypatch, core)

    response = client.get("/api/kubernetes/nodes")

    assert response.status_code == 403
    assert response.json["success"] is False


def test_kubernetes_config_fallback(monkeypatch):
    monkeypatch.setattr(kube_module, "_loaded_config", False)
    monkeypatch.setattr(kube_module, "_core_api", None)
    monkeypatch.setattr(kube_module, "_apps_api", None)
    monkeypatch.setattr(kube_module.os, "getenv", lambda key: None)

    monkeypatch.setattr(
        kube_module.config,
        "load_kube_config",
        Mock(side_effect=kube_module.ConfigException("missing"))
    )
    monkeypatch.setattr(
        kube_module.config,
        "load_incluster_config",
        Mock()
    )
    monkeypatch.setattr(kube_module.client, "CoreV1Api", Mock())
    monkeypatch.setattr(kube_module.client, "AppsV1Api", Mock())

    core, apps = kube_module.get_kubernetes_clients()

    assert core is not None
    assert apps is not None

    monkeypatch.setattr(kube_module, "_loaded_config", False)
    monkeypatch.setattr(kube_module, "_core_api", None)
    monkeypatch.setattr(kube_module, "_apps_api", None)


def test_kubernetes_api_error_helper(client):
    app = create_app()

    with app.app_context():
        response, status = kube_module.api_error(
            Exception("test error")
        )

    assert status == 503
    assert response.get_json()["success"] is False
    assert response.get_json()["message"] == "test error"
