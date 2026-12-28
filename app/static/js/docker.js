
/* ==========================================
   DEVOPS DAILY SIMULATOR
   DOCKER MANAGEMENT MODULE
========================================== */

const DOCKER_REFRESH_INTERVAL = 60000;


/* ==========================================
   DOCKER API HELPER WITH CSRF PROTECTION
========================================== */

async function dockerFetch(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();

    const headers = new Headers(options.headers || {});

    // Attach CSRF token to state-changing requests
    if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
        const csrfToken = document
            .querySelector('meta[name="csrf-token"]')
            ?.getAttribute("content");

        if (!csrfToken) {
            throw new Error("CSRF token is missing.");
        }

        headers.set("X-CSRFToken", csrfToken);
    }

    const response = await fetch(url, {
        ...options,
        method,
        headers
    });

    let data;

    try {
        data = await response.json();
    } catch {
        throw new Error("Invalid response from Docker API");
    }

    if (!response.ok || data.success === false) {
        throw new Error(
            data.error || data.message ||
            `Docker API error: ${response.status}`
        );
    }

    return data;
}


/* ==========================================
   DOM HELPER
========================================== */

function dockerSetText(id, value) {
    const element = document.getElementById(id);

    if (element) {
        element.textContent =
            value === null || value === undefined ? "--" : value;
    }
}


function dockerShowMessage(id, message, type = "") {
    const element = document.getElementById(id);

    if (!element) return;

    element.textContent = message;
    element.className = `operation-message ${type}`;
}


/* ==========================================
   CONTAINER STATUS CLASS
========================================== */

function dockerStatusClass(state) {
    const value = String(state || "").toLowerCase();

    if (value === "running") return "status-success";

    if (value === "exited" || value === "dead") {
        return "status-failed";
    }

    if (value === "restarting") return "status-running";

    return "status-neutral";
}


/* ==========================================
   1. LOAD DOCKER CONTAINERS
   API: /api/docker/containers
========================================== */

async function loadDockerContainers() {
    const table = document.getElementById("docker-container-table");

    if (!table) return;

    try {
        const data = await dockerFetch("/api/docker/containers");

        const containers = data.containers || [];

        const running = containers.filter(
            item => String(item.state).toLowerCase() === "running"
        ).length;

        const stopped = containers.length - running;

        // Update Docker summary cards
        dockerSetText("docker-total", containers.length);
        dockerSetText("docker-running", running);
        dockerSetText("docker-stopped", stopped);

        table.replaceChildren();

        if (containers.length === 0) {
            const row = document.createElement("tr");
            const cell = document.createElement("td");

            cell.colSpan = 7;
            cell.textContent = "No Docker containers found.";

            row.appendChild(cell);
            table.appendChild(row);

            dockerShowMessage(
                "docker-container-error",
                "Docker is connected, but no containers are available."
            );

            return;
        }

        dockerShowMessage("docker-container-error", "");

        // Render containers
        containers.forEach(container => {
            const row = document.createElement("tr");

            const values = [
                container.id,
                container.name,
                container.image,
                container.state,
                container.status,
                container.ports
            ];

            values.forEach((value, index) => {
                const cell = document.createElement("td");

                cell.textContent = value || "--";

                if (index === 3) {
                    cell.className = dockerStatusClass(value);
                }

                row.appendChild(cell);
            });

            // Action buttons
            const actionCell = document.createElement("td");

            const state = String(container.state || "").toLowerCase();

            if (state === "running") {
                actionCell.appendChild(
                    createDockerButton("Stop", "stop", container.id)
                );
            } else {
                actionCell.appendChild(
                    createDockerButton("Start", "start", container.id)
                );
            }

            actionCell.appendChild(
                createDockerButton("Restart", "restart", container.id)
            );

            actionCell.appendChild(
                createDockerLogsButton(container.id, container.name)
            );

            row.appendChild(actionCell);
            table.appendChild(row);
        });

    } catch (error) {
        console.error("Docker container error:", error);

        table.replaceChildren();

        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 7;
        cell.textContent = error.message;

        row.appendChild(cell);
        table.appendChild(row);

        dockerShowMessage(
            "docker-container-error",
            error.message,
            "error-text"
        );
    }
}


/* ==========================================
   2. CREATE DOCKER ACTION BUTTON
========================================== */

function createDockerButton(label, action, containerId) {
    const button = document.createElement("button");

    button.type = "button";
    button.textContent = label;
    button.className = "action-btn";

    button.addEventListener("click", () => {
        performDockerAction(containerId, action).catch(error => {
            console.error("Unexpected Docker action failure:", error);
        });
    });

    return button;
}


/* ==========================================
   3. DOCKER START / STOP / RESTART
   API: POST /api/docker/containers/ID/ACTION
========================================== */

async function performDockerAction(containerId, action) {
    const confirmed = window.confirm(
        `Are you sure you want to ${action} this container?`
    );

    if (!confirmed) return;

    dockerShowMessage(
        "docker-operation-message",
        `${action} operation in progress...`
    );

    try {
        const data = await dockerFetch(
            `/api/docker/containers/${encodeURIComponent(containerId)}/${action}`,
            {
                method: "POST"
            }
        );

        dockerShowMessage(
            "docker-operation-message",
            data.message || `Container ${action} successful.`,
            "success-text"
        );

        // Refresh container list after operation
        await loadDockerContainers();

    } catch (error) {
        console.error("Docker action error:", error);

        dockerShowMessage(
            "docker-operation-message",
            error.message,
            "error-text"
        );
    }
}


/* ==========================================
   4. CREATE CONTAINER LOGS BUTTON
========================================== */

function createDockerLogsButton(containerId, containerName) {
    const button = document.createElement("button");

    button.type = "button";
    button.textContent = "Logs";
    button.className = "action-btn";

    button.addEventListener("click", () => {
        loadDockerLogs(containerId, containerName).catch(error => {
            console.error("Unexpected Docker logs failure:", error);
        });
    });

    return button;
}


/* ==========================================
   5. LOAD CONTAINER LOGS
   API: /api/docker/containers/ID/logs
========================================== */

async function loadDockerLogs(containerId, containerName) {
    dockerSetText("logs-title", `Container Logs: ${containerName}`);

    dockerSetText("container-logs", "Loading logs...");

    dockerShowMessage("logs-error", "");

    try {
        const data = await dockerFetch(
            `/api/docker/containers/${encodeURIComponent(containerId)}/logs`
        );

        dockerSetText(
            "container-logs",
            data.logs || "No logs available."
        );

    } catch (error) {
        console.error("Docker logs error:", error);

        dockerSetText(
            "container-logs",
            "Unable to load container logs."
        );

        dockerShowMessage(
            "logs-error",
            error.message,
            "error-text"
        );
    }
}


/* ==========================================
   6. LOAD DOCKER IMAGES
   API: /api/docker/images
========================================== */

async function loadDockerImages() {
    const table = document.getElementById("docker-image-table");

    if (!table) return;

    try {
        const data = await dockerFetch("/api/docker/images");

        const images = data.images || [];

        dockerSetText(
            "docker-image-count",
            data.total_images ?? images.length
        );

        table.replaceChildren();

        if (images.length === 0) {
            const row = document.createElement("tr");
            const cell = document.createElement("td");

            cell.colSpan = 5;
            cell.textContent = "No Docker images found.";

            row.appendChild(cell);
            table.appendChild(row);

            return;
        }

        images.forEach(image => {
            const row = document.createElement("tr");

            const values = [
                image.repository,
                image.tag,
                image.id,
                image.size,
                image.created
            ];

            values.forEach(value => {
                const cell = document.createElement("td");

                cell.textContent = value || "--";

                row.appendChild(cell);
            });

            table.appendChild(row);
        });

        dockerShowMessage("docker-image-error", "");

    } catch (error) {
        console.error("Docker image error:", error);

        table.replaceChildren();

        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 5;
        cell.textContent = error.message;

        row.appendChild(cell);
        table.appendChild(row);

        dockerShowMessage(
            "docker-image-error",
            error.message,
            "error-text"
        );
    }
}


/* ==========================================
   7. REFRESH COMPLETE DOCKER DASHBOARD
========================================== */

async function refreshDockerData() {
    console.log("Refreshing Docker dashboard...");

    const results = await Promise.allSettled([
        loadDockerContainers(),
        loadDockerImages()
    ]);

    results.forEach((result, index) => {
        if (result.status === "rejected") {
            console.error(
                `Docker module ${index + 1} failed:`,
                result.reason
            );
        }
    });

    console.log("Docker dashboard refresh completed.");
}


/* ==========================================
   8. GLOBAL FUNCTION
   Called by dashboard.js
========================================== */

window.refreshDockerData = refreshDockerData;


/* ==========================================
   9. INITIAL LOAD AND AUTO REFRESH
========================================== */

document.addEventListener("DOMContentLoaded", () => {
    console.log("Docker JavaScript loaded.");

    // Initial Docker dashboard load
    refreshDockerData().catch(error => {
        console.error("Initial Docker refresh failed:", error);
    });

    // Automatic Docker refresh every 60 seconds
    setInterval(() => {
        refreshDockerData().catch(error => {
            console.error("Automatic Docker refresh failed:", error);
        });
    }, DOCKER_REFRESH_INTERVAL);
});
