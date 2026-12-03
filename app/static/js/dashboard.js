let revenueChartInstance = null;
let vehicleChartInstance = null;
let peakChartInstance = null;

function showToast(message, type = "success") {
    const container = document.getElementById("toastContainer");
    if (!container) return;
    const bgClass = type === "danger" ? "text-bg-danger" : "text-bg-success";
    const toastEl = document.createElement("div");
    toastEl.className = `toast align-items-center ${bgClass} border-0 show mb-2`;
    toastEl.innerHTML = `
        <div class="d-flex">
            <div class="toast-body small fw-medium">${message}</div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>`;
    container.appendChild(toastEl);
    setTimeout(() => toastEl.remove(), 4000);
}

function showReceiptModal(session) {
    const body = document.getElementById("receiptBody");
    if (!body) return;
    body.innerHTML = `
        <div class="p-3 rounded-3" style="background:#0d1320; border:1px solid rgba(148,163,184,0.18);">
            <div class="d-flex justify-content-between mb-2">
                <span class="text-secondary small">Ticket ID</span>
                <span class="fw-semibold">${session.ticket_code}</span>
            </div>
            <div class="d-flex justify-content-between mb-2">
                <span class="text-secondary small">Vehicle Plate</span>
                <span class="fw-semibold">${session.vehicle_number} (${session.vehicle_type})</span>
            </div>
            <div class="d-flex justify-content-between mb-2">
                <span class="text-secondary small">Released Bay</span>
                <span>${session.slot_code} &bull; ${session.floor_zone}</span>
            </div>
            <div class="d-flex justify-content-between mb-2">
                <span class="text-secondary small">Billable Duration</span>
                <span>${session.duration_minutes ?? 0} mins</span>
            </div>
            <hr class="border-secondary border-opacity-25">
            <div class="d-flex justify-content-between align-items-center">
                <span class="fw-semibold">Total Paid</span>
                <span class="fs-4 fw-bold text-success">₹${Number(session.total_fee).toFixed(2)}</span>
            </div>
        </div>`;
    new bootstrap.Modal(document.getElementById("receiptModal")).show();
}

async function apiRequest(url, options = {}) {
    const res = await fetch(url, {
        headers: { "Content-Type": "application/json" },
        ...options,
    });
    const data = await res.json();
    if (!res.ok) {
        throw new Error(data.error || "Operation failed.");
    }
    return data;
}

async function loadDashboardData() {
    if (!document.getElementById("dashboardRoot")) return;

    try {
        const summary = await apiRequest("/api/v1/dashboard/summary");
        const { kpis, charts } = summary;

        document.getElementById("kpiTotalSlots").textContent = kpis.total_slots;
        document.getElementById("kpiAvailText").textContent = `${kpis.available_slots} available • ${kpis.maintenance_slots} maint.`;
        document.getElementById("kpiOccupancy").textContent = `${kpis.occupancy_pct}%`;
        document.getElementById("kpiOccupiedText").textContent = `${kpis.occupied_slots} active vehicles`;
        document.getElementById("kpiTodayRev").textContent = `₹${kpis.today_revenue.toLocaleString("en-IN")}`;
        document.getElementById("kpiTotalRev").textContent = `₹${kpis.total_revenue.toLocaleString("en-IN")}`;

        renderCharts(charts);
        await loadSlotGrid();
    } catch (err) {
        showToast(err.message, "danger");
    }
}

async function loadSlotGrid() {
    const grid = document.getElementById("slotGridContainer");
    if (!grid) return;

    const status = document.getElementById("filterSlotStatus")?.value || "";
    const vType = document.getElementById("filterSlotType")?.value || "";
    const slots = await apiRequest(`/api/v1/slots?status=${status}&vehicle_type=${vType}`);

    if (!slots.length) {
        grid.innerHTML = `<div class="text-secondary small py-3">No parking bays match the selected filters.</div>`;
        return;
    }

    grid.innerHTML = slots.map(slot => {
        const plate = slot.active_session ? slot.active_session.vehicle_number : slot.floor_zone;
        const actionHint = slot.status === "OCCUPIED"
            ? "Click to Checkout"
            : (slot.status === "AVAILABLE" ? "Click for Maintenance" : "Click to Activate");

        return `
            <div class="slot-tile ${slot.status}" onclick="handleSlotClick(${slot.id}, '${slot.status}', ${slot.active_session ? slot.active_session.id : 'null'}, '${slot.slot_code}')">
                <div class="d-flex justify-content-between align-items-center mb-2">
                    <span class="fw-bold">${slot.slot_code}</span>
                    <span class="status-pill pill-${slot.status}">${slot.status}</span>
                </div>
                <div class="small fw-semibold text-truncate">${plate}</div>
                <div class="d-flex justify-content-between align-items-center mt-2">
                    <span class="badge bg-dark border border-secondary border-opacity-25">${slot.vehicle_type}</span>
                    <span class="text-secondary" style="font-size:0.7rem;">${actionHint}</span>
                </div>
            </div>`;
    }).join("");
}

async function handleSlotClick(slotId, status, activeSessionId, slotCode) {
    try {
        if (status === "OCCUPIED" && activeSessionId) {
            if (!confirm(`Check out vehicle in bay ${slotCode} and release slot?`)) return;
            const completed = await apiRequest("/api/v1/sessions/check-out", {
                method: "POST",
                body: JSON.stringify({ session_id: activeSessionId }),
            });
            showReceiptModal(completed);
            await loadDashboardData();
        } else {
            const nextStatus = status === "AVAILABLE" ? "MAINTENANCE" : "AVAILABLE";
            if (!confirm(`Switch bay ${slotCode} to ${nextStatus}?`)) return;
            await apiRequest(`/api/v1/slots/${slotId}/status`, {
                method: "PATCH",
                body: JSON.stringify({ status: nextStatus }),
            });
            showToast(`Bay ${slotCode} updated to ${nextStatus}.`);
            await loadDashboardData();
        }
    } catch (err) {
        showToast(err.message, "danger");
    }
}

function renderCharts(charts) {
    const commonGrid = { color: "rgba(148, 163, 184, 0.1)" };
    const commonTicks = { color: "#94a3b8", font: { size: 11 } };

    if (revenueChartInstance) revenueChartInstance.destroy();
    revenueChartInstance = new Chart(document.getElementById("revenueChart"), {
        type: "bar",
        data: {
            labels: charts.daily_revenue.labels,
            datasets: [{
                label: "Revenue (₹)",
                data: charts.daily_revenue.values,
                backgroundColor: "#6366f1",
                borderRadius: 6,
            }],
        },
        options: {
            plugins: { legend: { display: false } },
            scales: { x: { grid: { display: false }, ticks: commonTicks }, y: { grid: commonGrid, ticks: commonTicks } },
        },
    });

    if (vehicleChartInstance) vehicleChartInstance.destroy();
    vehicleChartInstance = new Chart(document.getElementById("vehicleChart"), {
        type: "doughnut",
        data: {
            labels: charts.vehicle_distribution.labels,
            datasets: [{
                data: charts.vehicle_distribution.values,
                backgroundColor: ["#10b981", "#6366f1", "#38bdf8"],
                borderWidth: 0,
            }],
        },
        options: {
            plugins: { legend: { position: "bottom", labels: { color: "#cbd5e1", boxWidth: 12 } } },
        },
    });

    if (peakChartInstance) peakChartInstance.destroy();
    peakChartInstance = new Chart(document.getElementById("peakHoursChart"), {
        type: "line",
        data: {
            labels: charts.peak_hours.labels,
            datasets: [{
                label: "Entries",
                data: charts.peak_hours.values,
                borderColor: "#34d399",
                backgroundColor: "rgba(52, 211, 153, 0.14)",
                fill: true,
                tension: 0.35,
                pointRadius: 2,
            }],
        },
        options: {
            plugins: { legend: { display: false } },
            scales: { x: { grid: { display: false }, ticks: { ...commonTicks, maxTicksLimit: 8 } }, y: { grid: commonGrid, ticks: commonTicks } },
        },
    });
}

async function loadSessionsTable() {
    const tbody = document.getElementById("sessionsTableBody");
    if (!tbody) return;

    const q = document.getElementById("searchSessionInput")?.value || "";
    const status = document.getElementById("filterSessionStatus")?.value || "";
    const vType = document.getElementById("filterSessionType")?.value || "";

    try {
        const sessions = await apiRequest(`/api/v1/sessions?q=${encodeURIComponent(q)}&status=${status}&vehicle_type=${vType}`);
        if (!sessions.length) {
            tbody.innerHTML = `<tr><td colspan="9" class="text-center text-secondary py-4">No matching parking sessions found.</td></tr>`;
            return;
        }
        tbody.innerHTML = sessions.map(s => `
            <tr>
                <td class="fw-medium">${s.ticket_code}</td>
                <td class="fw-semibold">${s.vehicle_number}</td>
                <td><span class="badge bg-dark border border-secondary border-opacity-25">${s.vehicle_type}</span></td>
                <td>${s.slot_code}</td>
                <td class="small text-secondary">${new Date(s.entry_time).toLocaleString()}</td>
                <td>${s.duration_minutes !== null ? s.duration_minutes + " mins" : "In Progress"}</td>
                <td class="fw-semibold text-success">₹${Number(s.total_fee).toFixed(2)}</td>
                <td><span class="status-pill ${s.status === 'ACTIVE' ? 'pill-OCCUPIED' : 'pill-AVAILABLE'}">${s.status}</span></td>
                <td class="text-end">
                    ${s.status === "ACTIVE"
                        ? `<button class="btn btn-sm btn-outline-danger" onclick="checkoutFromTable(${s.id})">Checkout</button>`
                        : `<span class="text-secondary small">Settled</span>`}
                </td>
            </tr>`).join("");
    } catch (err) {
        showToast(err.message, "danger");
    }
}

async function checkoutFromTable(sessionId) {
    try {
        const completed = await apiRequest("/api/v1/sessions/check-out", {
            method: "POST",
            body: JSON.stringify({ session_id: sessionId }),
        });
        showReceiptModal(completed);
        await loadSessionsTable();
    } catch (err) {
        showToast(err.message, "danger");
    }
}

document.addEventListener("DOMContentLoaded", () => {
    loadDashboardData();
    loadSessionsTable();

    document.getElementById("filterSlotStatus")?.addEventListener("change", loadSlotGrid);
    document.getElementById("filterSlotType")?.addEventListener("change", loadSlotGrid);
    document.getElementById("refreshHistoryBtn")?.addEventListener("click", loadSessionsTable);
    document.getElementById("searchSessionInput")?.addEventListener("keyup", (e) => {
        if (e.key === "Enter") loadSessionsTable();
    });

    document.getElementById("checkInForm")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        const formData = new FormData(e.target);
        try {
            const created = await apiRequest("/api/v1/sessions/check-in", {
                method: "POST",
                body: JSON.stringify(Object.fromEntries(formData)),
            });
            bootstrap.Modal.getInstance(document.getElementById("checkInModal")).hide();
            e.target.reset();
            showToast(`Allocated bay ${created.slot_code} to ${created.vehicle_number} (${created.ticket_code})`);
            loadDashboardData();
            loadSessionsTable();
        } catch (err) {
            showToast(err.message, "danger");
        }
    });

    document.getElementById("quickCheckoutForm")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        const formData = new FormData(e.target);
        try {
            const completed = await apiRequest("/api/v1/sessions/check-out", {
                method: "POST",
                body: JSON.stringify(Object.fromEntries(formData)),
            });
            bootstrap.Modal.getInstance(document.getElementById("quickCheckoutModal")).hide();
            e.target.reset();
            showReceiptModal(completed);
            loadDashboardData();
            loadSessionsTable();
        } catch (err) {
            showToast(err.message, "danger");
        }
    });

    document.querySelectorAll(".save-tariff-btn").forEach(btn => {
        btn.addEventListener("click", async (e) => {
            const row = e.target.closest("tr");
            const vType = row.dataset.vtype;
            try {
                await apiRequest(`/api/v1/tariffs/${vType}`, {
                    method: "PUT",
                    body: JSON.stringify({
                        base_fee: row.querySelector(".base-fee").value,
                        hourly_rate: row.querySelector(".hourly-rate").value,
                        grace_period_mins: row.querySelector(".grace-mins").value,
                        daily_max_cap: row.querySelector(".daily-cap").value,
                    }),
                });
                showToast(`Updated ${vType} tariff rules.`);
            } catch (err) {
                showToast(err.message, "danger");
            }
        });
    });

    document.getElementById("createSlotForm")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        const formData = new FormData(e.target);
        try {
            const slot = await apiRequest("/api/v1/slots", {
                method: "POST",
                body: JSON.stringify(Object.fromEntries(formData)),
            });
            e.target.reset();
            showToast(`Provisioned new bay ${slot.slot_code} in ${slot.floor_zone}.`);
        } catch (err) {
            showToast(err.message, "danger");
        }
    });
});
