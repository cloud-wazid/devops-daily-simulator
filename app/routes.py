
from flask import Blueprint, render_template, jsonify, request
import psutil
import platform
import time
import subprocess
import json
import re

main = Blueprint('main', __name__)

BOOT_TIME = psutil.boot_time()

ALLOWED_SERVICES = {'nginx', 'docker', 'jenkins'}
ALLOWED_DOCKER_ACTIONS = {'start', 'stop', 'restart'}


@main.route('/')
def home():
    return render_template('index.html')


@main.route('/api/health')
def health():
    return jsonify({
        "status": "healthy",
        "application": "DevOps Daily Simulator"
    })


# LINUX SYSTEM MONITORING

@main.route('/api/system')
def system_info():

    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')

    uptime_seconds = int(time.time() - BOOT_TIME)

    hours, remainder = divmod(uptime_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    return jsonify({
        "hostname": platform.node(),
        "os": platform.system(),
        "platform": platform.release(),
        "cpu_usage": psutil.cpu_percent(interval=0.5),
        "cpu_cores": psutil.cpu_count(),
        "ram_total": round(memory.total / (1024 ** 3), 2),
        "ram_used": round(memory.used / (1024 ** 3), 2),
        "ram_percent": memory.percent,
        "disk_total": round(disk.total / (1024 ** 3), 2),
        "disk_used": round(disk.used / (1024 ** 3), 2),
        "disk_percent": disk.percent,
        "uptime": f"{hours}h {minutes}m {seconds}s"
    })


@main.route('/api/processes')
def processes():

    process_list = []

    for process in psutil.process_iter(
        ['pid', 'name', 'username', 'cpu_percent', 'memory_percent']
    ):
        try:
            process_list.append(process.info)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    process_list.sort(
        key=lambda process: process.get('memory_percent') or 0,
        reverse=True
    )

    return jsonify({
        "processes": process_list[:15],
        "total_processes": len(process_list)
    })


@main.route('/api/disk-partitions')
def disk_partitions():

    partitions = []

    for partition in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(partition.mountpoint)

            partitions.append({
                "device": partition.device,
                "mountpoint": partition.mountpoint,
                "filesystem": partition.fstype,
                "total_gb": round(usage.total / (1024 ** 3), 2),
                "used_gb": round(usage.used / (1024 ** 3), 2),
                "percent": usage.percent
            })

        except (PermissionError, OSError):
            continue

    return jsonify({"partitions": partitions})


@main.route('/api/system-info')
def detailed_system_info():

    return jsonify({
        "hostname": platform.node(),
        "system": platform.system(),
        "release": platform.release(),
        "architecture": platform.machine(),
        "processor": platform.processor(),
        "cpu_cores": psutil.cpu_count(),
        "boot_time": psutil.boot_time()
    })


# SERVICE MANAGEMENT

def jenkins_status():
    import os
    import urllib.request
    url = os.getenv('JENKINS_URL', 'http://localhost:8080').rstrip('/')
    try:
        with urllib.request.urlopen(url + '/login', timeout=5):
            return 'active'
    except OSError:
        return 'inactive'


@main.route('/api/services')
def get_services():

    services = []

    for service in sorted(ALLOWED_SERVICES):

        if service == 'jenkins':
            services.append({'name': service, 'status': jenkins_status()})
            continue

        try:
            result = subprocess.run(
                ['systemctl', 'is-active', service],
                capture_output=True,
                text=True,
                timeout=5
            )

            status = result.stdout.strip() or 'unknown'

        except (subprocess.TimeoutExpired, FileNotFoundError):
            status = 'unknown'

        services.append({
            'name': service,
            'status': status
        })

    return jsonify({'services': services})


# DOCKER COMMAND HELPER

def run_docker_command(arguments, timeout=15):

    try:
        result = subprocess.run(
            ['docker'] + arguments,
            capture_output=True,
            text=True,
            timeout=timeout
        )

        if result.returncode != 0:
            return None, result.stderr.strip() or 'Docker command failed'

        return result.stdout, None

    except subprocess.TimeoutExpired:
        return None, 'Docker command timed out'

    except FileNotFoundError:
        return None, 'Docker CLI not found'


# DOCKER CONTAINER LIST

def get_container_list():

    output, error = run_docker_command([
        'ps', '-a', '--no-trunc', '--format', '{{json .}}'
    ])

    if error:
        return None, error

    containers = []

    for line in output.splitlines():

        if not line.strip():
            continue

        try:
            item = json.loads(line)

            containers.append({
                'id': item.get('ID', ''),
                'name': item.get('Names', ''),
                'image': item.get('Image', ''),
                'status': item.get('Status', ''),
                'state': item.get('State', ''),
                'ports': item.get('Ports', '')
            })

        except json.JSONDecodeError:
            continue

    return containers, None


@main.route('/api/docker/containers')
def docker_containers():

    containers, error = get_container_list()

    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 503

    return jsonify({
        'success': True,
        'total_containers': len(containers),
        'containers': containers
    })


# DOCKER IMAGES

@main.route('/api/docker/images')
def docker_images():

    output, error = run_docker_command([
        'images', '--format', '{{json .}}'
    ])

    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 503

    images = []

    for line in output.splitlines():

        if not line.strip():
            continue

        try:
            item = json.loads(line)

            images.append({
                'repository': item.get('Repository', ''),
                'tag': item.get('Tag', ''),
                'id': item.get('ID', ''),
                'size': item.get('Size', ''),
                'created': item.get('CreatedSince', '')
            })

        except json.JSONDecodeError:
            continue

    return jsonify({
        'success': True,
        'total_images': len(images),
        'images': images
    })


# FIND A REAL EXISTING CONTAINER

def find_container(container_id):

    if not container_id or not re.fullmatch(
        r'[a-zA-Z0-9_.-]{1,128}',
        container_id
    ):
        return None

    containers, error = get_container_list()

    if error:
        return None

    for container in containers:

        if (
            container['id'] == container_id
            or container['name'] == container_id
        ):
            return container

    return None


# DOCKER START / STOP / RESTART

@main.route(
    '/api/docker/containers/<container_id>/<action>',
    methods=['POST']
)
def docker_container_action(container_id, action):

    if action not in ALLOWED_DOCKER_ACTIONS:
        return jsonify({
            'success': False,
            'error': 'Invalid Docker action'
        }), 400

    container = find_container(container_id)

    if container is None:
        return jsonify({
            'success': False,
            'error': 'Container not found'
        }), 404

    # Use the verified full container ID, not raw user input.
    output, error = run_docker_command([
        action,
        container['id']
    ], timeout=30)

    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 500

    return jsonify({
        'success': True,
        'message': (
            f"Container {container['name']} "
            f"{action} command executed successfully"
        ),
        'container': container['name'],
        'action': action
    })


# DOCKER CONTAINER LOGS

@main.route('/api/docker/containers/<container_id>/logs')
def docker_container_logs(container_id):

    container = find_container(container_id)

    if container is None:
        return jsonify({
            'success': False,
            'error': 'Container not found'
        }), 404

    output, error = run_docker_command([
        'logs',
        '--tail',
        '50',
        container['id']
    ], timeout=15)

    if error:
        return jsonify({
            'success': False,
            'error': error
        }), 500

    return jsonify({
        'success': True,
        'container': container['name'],
        'logs': output
    })
