
/* ==========================================
   DEVOPS DAILY SIMULATOR
   MAIN DASHBOARD JAVASCRIPT
========================================== */

const API_REFRESH_INTERVAL = 60000;


/* ==========================================
   COMMON API HELPER
========================================== */

async function fetchJSON(url) {
    const response = await fetch(url);

    let data;

    try {
        data = await response.json();
    } catch {
        throw new Error(`Invalid API response: ${url}`);
    }

    if (!response.ok || data.success === false) {
        throw new Error(
            data.error || data.message || `Request failed: ${response.status}`
        );
    }

    return data;
}


/* ==========================================
   COMMON DOM HELPERS
========================================== */

function setText(id, value) {
    const element = document.getElementById(id);

    if (element) {
        element.textContent =
            value === null || value === undefined ? "--" : value;
    }
}


function setProgress(id, value) {
    const element = document.getElementById(id);

    if (!element) return;

    const percentage = Number(value);

    element.style.width =
        Number.isFinite(percentage)
            ? `${Math.max(0, Math.min(100, percentage))}%`
            : "0%";
}


function showError(id, message) {
    const element = document.getElementById(id);

    if (!element) return;

    element.textContent = message;
    element.className = "operation-message error-text";
}


function clearError(id) {
    const element = document.getElementById(id);

    if (element) {
        element.textContent = "";
        element.className = "operation-message";
    }
}


/* ==========================================
   SAFE TABLE RENDERING
========================================== */

function renderTable(containerId, columns, rows, emptyMessage = "No records found.") {

    const container = document.getElementById(containerId);

    if (!container) return;

    container.replaceChildren();

    if (!rows || rows.length === 0) {
        const message = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = columns.length;
        cell.textContent = emptyMessage;

        message.appendChild(cell);
        container.appendChild(message);

        return;
    }

    rows.forEach(row => {
        const tableRow = document.createElement("tr");

        columns.forEach(column => {
            const cell = document.createElement("td");

            const value = row[column.key];

            cell.textContent =
                value === null || value === undefined || value === ""
                    ? "--"
                    : String(value);

            tableRow.appendChild(cell);
        });

        container.appendChild(tableRow);
    });
}


/* ==========================================
   1. LINUX SYSTEM MONITORING
   API: /api/system
========================================== */

async function refreshSystem() {

    try {
        const data = await fetchJSON("/api/system");

        // CPU usage
        setText("cpu", `${data.cpu_usage}%`);
        setProgress("cpu-bar", data.cpu_usage);

        // RAM usage
        setText("ram", `${data.ram_percent}%`);
        setProgress("ram-bar", data.ram_percent);

        setText(
            "ram-details",
            `${data.ram_used} GB used / ${data.ram_total} GB total`
        );

        // Disk usage
        setText("disk", `${data.disk_percent}%`);
        setProgress("disk-bar", data.disk_percent);

        setText(
            "disk-details",
            `${data.disk_used} GB used / ${data.disk_total} GB total`
        );

        // Uptime
        setText("uptime", data.uptime);

        // System information
        setText("hostname", data.hostname);
        setText("os", data.os);
        setText("platform", data.platform);
        setText("cpu-count", data.cpu_cores);

        // CPU core information
        setText("cores", `${data.cpu_cores} CPU cores`);

        // Last update timestamp
        setText(
            "last-updated",
            `Last updated: ${new Date().toLocaleTimeString()}`
        );

        clearError("error");

    } catch (error) {
        console.error("System monitoring error:", error);

        showError("error", error.message);

        setText("last-updated", "System API unavailable");
    }
}


/* ==========================================
   2. SERVICE MANAGEMENT
   API: /api/services
========================================== */

async function refreshServices() {

    try {
        const data = await fetchJSON("/api/services");

        const services = data.services || [];

        services.forEach(service => {

            const name = service.name.toLowerCase();

            const statusElement = {
                docker: "docker-status",
                jenkins: "jenkins-status",
                nginx: "nginx-status"
            }[name];

            if (!statusElement) return;

            const element = document.getElementById(statusElement);

            if (!element) return;

            const status = service.status || "unknown";

            element.textContent = status.toUpperCase();

            if (status === "active") {
                element.className = "status-success";
            } else if (status === "inactive" || status === "failed") {
                element.className = "status-failed";
            } else {
                element.className = "status-neutral";
            }
        });

        clearError("service-error");

    } catch (error) {
        console.error("Service monitoring error:", error);

        showError("service-error", error.message);
    }
}


/* ==========================================
   3. LINUX PROCESS MONITORING
   API: /api/processes
========================================== */

async function refreshProcesses() {

    try {
        const data = await fetchJSON("/api/processes");

        const processes = data.processes || [];

        setText("total-processes", data.total_processes ?? processes.length);

        const rows = processes.map(process => ({
            pid: process.pid,
            name: process.name,
            username: process.username,
            cpu_percent: `${process.cpu_percent ?? 0}%`,
            memory_percent: `${Number(process.memory_percent || 0).toFixed(2)}%`
        }));

        renderTable(
            "process-table",
            [
                { label: "PID", key: "pid" },
                { label: "Process Name", key: "name" },
                { label: "User", key: "username" },
                { label: "CPU Usage", key: "cpu_percent" },
                { label: "Memory Usage", key: "memory_percent" }
            ],
            rows,
            "No running processes found."
        );

    } catch (error) {
        console.error("Process monitoring error:", error);

        const table = document.getElementById("process-table");

        if (table) {
            table.innerHTML = "";

            const row = document.createElement("tr");
            const cell = document.createElement("td");

            cell.colSpan = 5;
            cell.textContent = error.message;

            row.appendChild(cell);
            table.appendChild(row);
        }
    }
}


/* ==========================================
   4. DISK PARTITION MONITORING
   API: /api/disk-partitions
========================================== */

async function refreshDiskPartitions() {

    try {
        const data = await fetchJSON("/api/disk-partitions");

        const partitions = data.partitions || [];

        const rows = partitions.map(partition => ({
            device: partition.device,
            mountpoint: partition.mountpoint,
            filesystem: partition.filesystem,
            used_total: `${partition.used_gb} GB / ${partition.total_gb} GB`,
            percent: `${partition.percent}%`
        }));

        renderTable(
            "partition-table",
            [
                { label: "Device", key: "device" },
                { label: "Mount Point", key: "mountpoint" },
                { label: "Filesystem", key: "filesystem" },
                { label: "Used / Total", key: "used_total" },
                { label: "Usage", key: "percent" }
            ],
            rows,
            "No disk partitions found."
        );

    } catch (error) {
        console.error("Disk partition error:", error);

        const table = document.getElementById("partition-table");

        if (table) {
            table.innerHTML = "";

            const row = document.createElement("tr");
            const cell = document.createElement("td");

            cell.colSpan = 5;
            cell.textContent = error.message;

            row.appendChild(cell);
            table.appendChild(row);
        }
    }
}


/* ==========================================
   5. DOCKER MONITORING
   Docker functionality remains in docker.js
========================================== */

async function refreshDocker() {

    try {
        if (typeof window.refreshDockerData === "function") {
            await window.refreshDockerData();
            return;
        }

        if (typeof window.loadDocker === "function") {
            await window.loadDocker();
            return;
        }

        console.warn(
            "Docker refresh function not found in docker.js"
        );

    } catch (error) {
        console.error("Docker monitoring error:", error);

        showError("docker-container-error", error.message);
    }
}


/* ==========================================
   6. REFRESH ALL DASHBOARD MODULES
========================================== */

async function refreshDashboard() {

    console.log("Refreshing DevOps Daily Simulator...");

    const results = await Promise.allSettled([

        // Linux
        refreshSystem(),

        // Services
        refreshServices(),

        // Linux processes
        refreshProcesses(),

        // Disk partitions
        refreshDiskPartitions(),

        // Docker
        refreshDocker()

        // Jenkins, AWS and Kubernetes are handled
        // by the inline scripts in index.html.
    ]);

    results.forEach((result, index) => {

        if (result.status === "rejected") {
            console.error(
                `Dashboard module ${index + 1} failed:`,
                result.reason
            );
        }

    });

    console.log("Dashboard refresh completed.");
}


/* ==========================================
   7. INITIAL LOAD AND AUTO REFRESH
========================================== */

document.addEventListener("DOMContentLoaded", () => {

    console.log("DevOps Dashboard JavaScript loaded.");

    // Initial dashboard data
    refreshDashboard();

    // Automatic refresh every 60 seconds
    setInterval(refreshDashboard, API_REFRESH_INTERVAL);

});
