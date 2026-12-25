
import pytest

from app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as test_client:
        yield test_client


def test_home_page(client):
    response = client.get("/")
    assert response.status_code == 200


def test_health_endpoint(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.is_json


def test_system_endpoint(client):
    response = client.get("/api/system")

    assert response.status_code == 200
    assert response.is_json


def test_processes_endpoint(client):
    response = client.get("/api/processes")

    assert response.status_code == 200
    assert response.is_json


def test_disk_partitions_endpoint(client):
    response = client.get("/api/disk-partitions")

    assert response.status_code == 200
    assert response.is_json


def test_services_endpoint(client):
    response = client.get("/api/services")

    assert response.status_code == 200
    assert response.is_json


def test_docker_containers_endpoint(client):
    response = client.get("/api/docker/containers")

    assert response.status_code == 200
    assert response.is_json


def test_docker_images_endpoint(client):
    response = client.get("/api/docker/images")

    assert response.status_code == 200
    assert response.is_json


def test_metrics_endpoint(client):
    response = client.get("/metrics")

    assert response.status_code == 200
    assert b"devops_simulator_requests_total" in response.data
