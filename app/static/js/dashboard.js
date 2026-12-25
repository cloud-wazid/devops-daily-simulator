
async function loadSystemInfo() {
    try {
        const response = await fetch('/api/system');
        if (!response.ok) throw new Error('System API failed');

        const data = await response.json();

        document.getElementById('cpu').textContent = data.cpu_usage + '%';
        document.getElementById('ram').textContent = data.ram_percent + '%';
        document.getElementById('disk').textContent = data.disk_percent + '%';
        document.getElementById('uptime').textContent = data.uptime;

        document.getElementById('cpu-bar').style.width =
            data.cpu_usage + '%';

        document.getElementById('ram-bar').style.width =
            data.ram_percent + '%';

        document.getElementById('disk-bar').style.width =
            data.disk_percent + '%';

        document.getElementById('cores').textContent =
            data.cpu_cores + ' CPU cores';

        document.getElementById('ram-details').textContent =
            `${data.ram_used} / ${data.ram_total} GB`;

        document.getElementById('disk-details').textContent =
            `${data.disk_used} / ${data.disk_total} GB`;

        document.getElementById('hostname').textContent = data.hostname;
        document.getElementById('os').textContent = data.os;
        document.getElementById('platform').textContent = data.platform;
        document.getElementById('cpu-count').textContent = data.cpu_cores;

        document.getElementById('error').textContent = '';

    } catch (err) {
        document.getElementById('error').textContent = err.message;
    }
}

async function loadProcesses() {
    try {
        const response = await fetch('/api/processes');
        if (!response.ok) throw new Error('Process API failed');

        const data = await response.json();

        document.getElementById('total-processes').textContent =
            data.total_processes;

        document.getElementById('process-table').innerHTML =
            data.processes.map(process => `
                <tr>
                    <td>${escapeHTML(process.pid)}</td>
                    <td>${escapeHTML(process.name || 'Unknown')}</td>
                    <td>${escapeHTML(process.username || 'Unknown')}</td>
                    <td>${Number(process.cpu_percent || 0).toFixed(1)}%</td>
                    <td>${Number(process.memory_percent || 0).toFixed(2)}%</td>
                </tr>
            `).join('');

    } catch (err) {
        document.getElementById('process-table').innerHTML =
            '<tr><td colspan="5">Unable to load processes</td></tr>';
    }
}

async function loadPartitions() {
    try {
        const response = await fetch('/api/disk-partitions');
        if (!response.ok) throw new Error('Disk API failed');

        const data = await response.json();

        document.getElementById('partition-table').innerHTML =
            data.partitions.map(partition => `
                <tr>
                    <td>${escapeHTML(partition.device)}</td>
                    <td>${escapeHTML(partition.mountpoint)}</td>
                    <td>${escapeHTML(partition.filesystem)}</td>
                    <td>${partition.used_gb} / ${partition.total_gb} GB</td>
                    <td>${partition.percent}%</td>
                </tr>
            `).join('');

    } catch (err) {
        document.getElementById('partition-table').innerHTML =
            '<tr><td colspan="5">Unable to load partitions</td></tr>';
    }
}

async function loadServices() {
    try {
        const response = await fetch('/api/services');
        if (!response.ok) throw new Error('Service API failed');

        const data = await response.json();

        data.services.forEach(service => {
            const element = document.getElementById(
                service.name + '-status'
            );

            if (element) {
                element.textContent = service.status.toUpperCase();

                element.style.color =
                    service.status === 'active'
                    ? '#22c55e'
                    : '#ef4444';
            }
        });

        document.getElementById('service-error').textContent = '';

    } catch (err) {
        document.getElementById('service-error').textContent =
            err.message;
    }
}

async function refreshDashboard() {
    await Promise.all([
        loadSystemInfo(),
        loadProcesses(),
        loadPartitions(),
        loadServices(),
        loadDockerContainers(),
        loadDockerImages()
    ]);

    document.getElementById('last-updated').textContent =
        'Updated: ' + new Date().toLocaleTimeString();
}

refreshDashboard();

setInterval(refreshDashboard, 10000);
