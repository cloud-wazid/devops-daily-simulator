
function escapeHTML(value) {
    return String(value ?? '').replace(/[&<>"']/g, character => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    })[character]);
}

async function loadDockerContainers() {
    const table = document.getElementById('docker-container-table');

    try {
        const response = await fetch('/api/docker/containers');
        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Docker API failed');
        }

        const containers = data.containers || [];
        const running = containers.filter(
            container => container.state === 'running'
        ).length;

        document.getElementById('docker-total').textContent =
            data.total_containers;

        document.getElementById('docker-running').textContent = running;

        document.getElementById('docker-stopped').textContent =
            containers.length - running;

        if (!containers.length) {
            table.innerHTML =
                '<tr><td colspan="7">No Docker containers found</td></tr>';
            return;
        }

        table.innerHTML = containers.map(container => {
            const id = escapeHTML(container.id);
            const name = escapeHTML(container.name);
            const isRunning = container.state === 'running';

            return `
                <tr>
                    <td>${escapeHTML(container.id.substring(0, 12))}</td>
                    <td>${name}</td>
                    <td>${escapeHTML(container.image)}</td>
                    <td style="color:${isRunning ? '#22c55e' : '#ef4444'}">
                        ${escapeHTML(container.state)}
                    </td>
                    <td>${escapeHTML(container.status)}</td>
                    <td>${escapeHTML(container.ports || '-')}</td>
                    <td>
                        <div class="docker-actions">
                            <button class="start-btn"
                                onclick="containerAction('${id}', 'start')"
                                ${isRunning ? 'disabled' : ''}>
                                Start
                            </button>

                            <button class="stop-btn"
                                onclick="containerAction('${id}', 'stop')"
                                ${!isRunning ? 'disabled' : ''}>
                                Stop
                            </button>

                            <button class="restart-btn"
                                onclick="containerAction('${id}', 'restart')"
                                ${!isRunning ? 'disabled' : ''}>
                                Restart
                            </button>

                            <button class="logs-btn"
                                onclick="loadContainerLogs('${id}', '${name}')">
                                Logs
                            </button>
                        </div>
                    </td>
                </tr>
            `;
        }).join('');

        document.getElementById('docker-container-error').textContent = '';

    } catch (err) {
        table.innerHTML =
            '<tr><td colspan="7">Unable to load containers</td></tr>';

        document.getElementById('docker-container-error').textContent =
            err.message;
    }
}

async function loadDockerImages() {
    const table = document.getElementById('docker-image-table');

    try {
        const response = await fetch('/api/docker/images');
        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Docker images API failed');
        }

        const images = data.images || [];

        document.getElementById('docker-image-count').textContent =
            data.total_images;

        if (!images.length) {
            table.innerHTML =
                '<tr><td colspan="5">No Docker images found</td></tr>';
            return;
        }

        table.innerHTML = images.map(image => `
            <tr>
                <td>${escapeHTML(image.repository)}</td>
                <td>${escapeHTML(image.tag)}</td>
                <td>${escapeHTML(image.id)}</td>
                <td>${escapeHTML(image.size)}</td>
                <td>${escapeHTML(image.created)}</td>
            </tr>
        `).join('');

        document.getElementById('docker-image-error').textContent = '';

    } catch (err) {
        table.innerHTML =
            '<tr><td colspan="5">Unable to load images</td></tr>';

        document.getElementById('docker-image-error').textContent =
            err.message;
    }
}

async function containerAction(containerId, action) {
    if (!['start', 'stop', 'restart'].includes(action)) return;

    if (action !== 'start') {
        const confirmed = confirm(
            `Are you sure you want to ${action} this container?`
        );

        if (!confirmed) return;
    }

    const message = document.getElementById(
        'docker-operation-message'
    );

    message.className = 'operation-message';
    message.textContent = `${action} operation in progress...`;

    try {
        const response = await fetch(
            `/api/docker/containers/${encodeURIComponent(containerId)}/${action}`,
            { method: 'POST' }
        );

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Docker operation failed');
        }

        message.className = 'operation-message success';
        message.textContent = data.message;

        await loadDockerContainers();

    } catch (err) {
        message.className = 'operation-message error';
        message.textContent = err.message;
    }
}

async function loadContainerLogs(containerId, containerName) {
    const output = document.getElementById('container-logs');
    const title = document.getElementById('logs-title');
    const error = document.getElementById('logs-error');

    title.textContent = `Logs: ${containerName}`;
    output.textContent = 'Loading logs...';
    error.textContent = '';

    try {
        const response = await fetch(
            `/api/docker/containers/${encodeURIComponent(containerId)}/logs`
        );

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Unable to load logs');
        }

        output.textContent = data.logs || 'No logs available';

    } catch (err) {
        output.textContent = 'Unable to load container logs';
        error.textContent = err.message;
    }
}
