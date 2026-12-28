
import os

from flask import Blueprint, jsonify
from kubernetes import client, config
from kubernetes.config.config_exception import ConfigException
from kubernetes.client.exceptions import ApiException

kubernetes_bp = Blueprint("kubernetes", __name__)

_core_api = None
_apps_api = None
_loaded_config = False


def get_kubernetes_clients():
    global _core_api, _apps_api, _loaded_config

    if _loaded_config and _core_api and _apps_api:
        return _core_api, _apps_api

    kubeconfig = os.getenv("KUBECONFIG")

    try:
        if kubeconfig:
            config.load_kube_config(config_file=kubeconfig)
        else:
            config.load_kube_config()

    except ConfigException:
        config.load_incluster_config()

    _core_api = client.CoreV1Api()
    _apps_api = client.AppsV1Api()
    _loaded_config = True

    return _core_api, _apps_api


def api_error(error):
    if isinstance(error, ApiException):
        message = error.reason or str(error)
        status = error.status or 503
    else:
        message = str(error)
        status = 503

    return jsonify({
        "success": False,
        "message": message
    }), status


@kubernetes_bp.route("/api/kubernetes/health")
def kubernetes_health():
    try:
        core_api, _ = get_kubernetes_clients()

        version = client.VersionApi().get_code()
        nodes = core_api.list_node()

        ready_nodes = sum(
            1 for node in nodes.items
            if any(
                condition.type == "Ready"
                and condition.status == "True"
                for condition in (node.status.conditions or [])
            )
        )

        return jsonify({
            "success": True,
            "message": "Kubernetes connected successfully",
            "cluster": os.getenv("KUBERNETES_CLUSTER", "minikube"),
            "version": version.git_version,
            "total_nodes": len(nodes.items),
            "ready_nodes": ready_nodes
        })

    except Exception as error:
        return api_error(error)


@kubernetes_bp.route("/api/kubernetes/nodes")
def kubernetes_nodes():
    try:
        core_api, _ = get_kubernetes_clients()
        response = core_api.list_node()

        nodes = []

        for node in response.items:
            conditions = node.status.conditions or []

            ready = any(
                condition.type == "Ready"
                and condition.status == "True"
                for condition in conditions
            )

            labels = node.metadata.labels or {}

            roles = [
                key.split("/")[-1]
                for key in labels
                if key.startswith("node-role.kubernetes.io/")
            ]

            nodes.append({
                "name": node.metadata.name,
                "status": "Ready" if ready else "NotReady",
                "roles": roles,
                "kubelet_version": node.status.node_info.kubelet_version,
                "os": node.status.node_info.operating_system,
                "architecture": node.status.node_info.architecture
            })

        return jsonify({
            "success": True,
            "total_nodes": len(nodes),
            "nodes": nodes
        })

    except Exception as error:
        return api_error(error)


@kubernetes_bp.route("/api/kubernetes/namespaces")
def kubernetes_namespaces():
    try:
        core_api, _ = get_kubernetes_clients()
        response = core_api.list_namespace()

        namespaces = [{
            "name": item.metadata.name,
            "status": item.status.phase
        } for item in response.items]

        return jsonify({
            "success": True,
            "total_namespaces": len(namespaces),
            "namespaces": namespaces
        })

    except Exception as error:
        return api_error(error)


@kubernetes_bp.route("/api/kubernetes/pods")
def kubernetes_pods():
    try:
        core_api, _ = get_kubernetes_clients()
        response = core_api.list_pod_for_all_namespaces()

        pods = []

        for pod in response.items:
            statuses = pod.status.container_statuses or []

            ready_count = sum(
                1 for status in statuses if status.ready
            )

            pods.append({
                "name": pod.metadata.name,
                "namespace": pod.metadata.namespace,
                "status": pod.status.phase or "Unknown",
                "ready": f"{ready_count}/{len(statuses)}",
                "restarts": sum(
                    status.restart_count for status in statuses
                ),
                "node": pod.spec.node_name
            })

        return jsonify({
            "success": True,
            "total_pods": len(pods),
            "pods": pods
        })

    except Exception as error:
        return api_error(error)


@kubernetes_bp.route("/api/kubernetes/deployments")
def kubernetes_deployments():
    try:
        _, apps_api = get_kubernetes_clients()
        response = apps_api.list_deployment_for_all_namespaces()

        deployments = []

        for item in response.items:
            deployments.append({
                "name": item.metadata.name,
                "namespace": item.metadata.namespace,
                "replicas": item.spec.replicas or 0,
                "ready_replicas": item.status.ready_replicas or 0,
                "available_replicas": item.status.available_replicas or 0
            })

        return jsonify({
            "success": True,
            "total_deployments": len(deployments),
            "deployments": deployments
        })

    except Exception as error:
        return api_error(error)


@kubernetes_bp.route("/api/kubernetes/services")
def kubernetes_services():
    try:
        core_api, _ = get_kubernetes_clients()
        response = core_api.list_service_for_all_namespaces()

        services = []

        for item in response.items:
            services.append({
                "name": item.metadata.name,
                "namespace": item.metadata.namespace,
                "type": item.spec.type,
                "cluster_ip": item.spec.cluster_ip,
                "ports": [
                    {
                        "port": port.port,
                        "protocol": port.protocol
                    }
                    for port in (item.spec.ports or [])
                ]
            })

        return jsonify({
            "success": True,
            "total_services": len(services),
            "services": services
        })

    except Exception as error:
        return api_error(error)
