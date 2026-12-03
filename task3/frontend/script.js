
const API_BASE_URL = "http://127.0.0.1:8000";

// DOM ELEMENTS
const periodSelect = document.getElementById("periodSelect");
const indicatorSelect = document.getElementById("indicatorSelect");
const refreshButton = document.getElementById("refreshButton");

const connectionStatus = document.getElementById("connectionStatus");
const errorMessage = document.getElementById("errorMessage");

const indicatorCount = document.getElementById("indicatorCount");
const districtCount = document.getElementById("districtCount");
const averageCompleteness = document.getElementById("averageCompleteness");

const healthDataTable = document.getElementById("healthDataTable");
const completenessList = document.getElementById("completenessList");

let dashboardInitialized = false;
let reportRequestId = 0;
let dashboardLoading = false;


// DISABLE FILTERS DURING INITIAL LOADING
periodSelect.disabled = true;
indicatorSelect.disabled = true;


// API REQUEST
async function apiRequest(endpoint) {
    const response = await fetch(`${API_BASE_URL}${endpoint}`);

    if (!response.ok) {
        throw new Error(`API request failed: HTTP ${response.status}`);
    }

    return response.json();
}


// ERROR HANDLING
function showError(message) {
    errorMessage.textContent = message;
    errorMessage.hidden = false;
}

function clearError() {
    errorMessage.textContent = "";
    errorMessage.hidden = true;
}


// PERIOD FORMATTING
function formatPeriod(period) {
    if (!period || !/^\d{6}$/.test(period)) {
        return period || "—";
    }

    const year = period.substring(0, 4);
    const month = Number(period.substring(4, 6));

    const monthNames = [
        "January", "February", "March",
        "April", "May", "June",
        "July", "August", "September",
        "October", "November", "December"
    ];

    return monthNames[month - 1]
        ? `${monthNames[month - 1]} ${year}`
        : period;
}


// POPULATE INDICATORS
function populateIndicators(indicators) {
    const currentSelection = indicatorSelect.value;

    indicatorSelect.replaceChildren();

    indicators.forEach(indicator => {
        const option = new Option(
            indicator.name,
            indicator.name
        );

        indicatorSelect.add(option);
    });

    if (
        indicators.some(item => item.name === currentSelection)
    ) {
        indicatorSelect.value = currentSelection;
    }

    indicatorCount.textContent = indicators.length;
}


// POPULATE PERIODS
function populatePeriods(periods) {
    const currentSelection = periodSelect.value;

    periodSelect.replaceChildren();

    periods.forEach(period => {
        const option = new Option(
            formatPeriod(period),
            period
        );

        periodSelect.add(option);
    });

    if (periods.includes(currentSelection)) {
        periodSelect.value = currentSelection;
    } else if (periods.length > 0) {
        periodSelect.value = periods[0];
    }

    if (periods.length === 0) {
        periodSelect.add(
            new Option("No reporting periods available", "")
        );
    }
}


// RENDER HEALTH DATA
function renderHealthData(data, selectedPeriod) {
    healthDataTable.innerHTML = "";

    if (!data || data.length === 0) {
        healthDataTable.innerHTML = `
            <tr>
                <td colspan="3" class="empty-state">
                    No health records found for this selection.
                </td>
            </tr>
        `;
        return;
    }

    data.forEach(record => {
        const row = document.createElement("tr");

        const districtCell = document.createElement("td");
        districtCell.textContent =
            record.organisation_unit || "Unknown district";

        const valueCell = document.createElement("td");
        valueCell.textContent = Number(record.value).toLocaleString(
            undefined,
            { maximumFractionDigits: 2 }
        );
        valueCell.className = "value-cell";

        const periodCell = document.createElement("td");
        periodCell.textContent = formatPeriod(
            record.period || selectedPeriod
        );

        row.append(
            districtCell,
            valueCell,
            periodCell
        );

        healthDataTable.appendChild(row);
    });
}


// RENDER COMPLETENESS
function renderCompleteness(districts) {
    completenessList.innerHTML = "";

    if (!districts || districts.length === 0) {
        completenessList.innerHTML = `
            <p class="empty-state">
                No district records available.
            </p>
        `;

        districtCount.textContent = "0";
        averageCompleteness.textContent = "—";

        return;
    }

    districtCount.textContent = districts.length;

    const total = districts.reduce(
        (sum, district) =>
            sum + Number(district.completeness_percentage || 0),
        0
    );

    const average = total / districts.length;

    averageCompleteness.textContent = `${average.toFixed(1)}%`;

    districts.forEach(district => {
        const percentage = Number(
            district.completeness_percentage || 0
        );

        const isGood = percentage >= 80;

        const item = document.createElement("div");
        item.className = "completeness-item";

        const top = document.createElement("div");
        top.className = "completeness-top";

        const name = document.createElement("span");
        name.className = "district-name";
        name.textContent = district.district;

        const value = document.createElement("span");
        value.className =
            `completeness-value ${isGood ? "good" : "low"}`;
        value.textContent = `${percentage.toFixed(2)}%`;

        top.append(name, value);

        const track = document.createElement("div");
        track.className = "progress-track";

        const fill = document.createElement("div");
        fill.className =
            `progress-fill ${isGood ? "" : "low"}`;

        fill.style.width =
            `${Math.min(100, Math.max(0, percentage))}%`;

        track.appendChild(fill);

        const meta = document.createElement("p");
        meta.className = "completeness-meta";

        meta.textContent =
            `${district.reported_indicators} of ` +
            `${district.expected_indicators} indicators reported`;

        item.append(top, track, meta);

        completenessList.appendChild(item);
    });
}


// LOAD REPORTS ONLY
// This function never rebuilds the dropdown options.
async function loadReports() {
    const requestId = ++reportRequestId;

    const indicator = indicatorSelect.value;
    const period = periodSelect.value;

    if (!indicator || !period) {
        return;
    }

    clearError();

    try {
        const params = new URLSearchParams({
            indicator,
            period,
            level: "district"
        });

        const [healthData, completenessData] = await Promise.all([
            apiRequest(`/data?${params.toString()}`),
            apiRequest(
                `/completeness?period=${encodeURIComponent(period)}`
            )
        ]);

        // Ignore outdated responses.
        if (requestId !== reportRequestId) {
            return;
        }

        renderHealthData(
            healthData.data || [],
            period
        );

        renderCompleteness(
            completenessData.districts || []
        );

    } catch (error) {
        if (requestId !== reportRequestId) {
            return;
        }

        showError(
            `Unable to refresh dashboard: ${error.message}`
        );
    }
}


// INITIAL DASHBOARD LOADING
// This function runs on page startup only.
async function loadDashboard() {
    if (dashboardLoading) return;

    dashboardLoading = true;

    clearError();

    refreshButton.disabled = true;
    refreshButton.textContent = "Loading...";

    periodSelect.disabled = true;
    indicatorSelect.disabled = true;

    try {
        connectionStatus.textContent = "Connecting...";

        const [indicators, periodsResponse] = await Promise.all([
            apiRequest("/indicators"),
            apiRequest("/periods")
        ]);

        if (!Array.isArray(indicators)) {
            throw new Error(
                "The indicators endpoint returned an unexpected response."
            );
        }

        const periods = Array.isArray(periodsResponse)
            ? periodsResponse
            : periodsResponse.periods;

        if (!Array.isArray(periods)) {
            throw new Error(
                "The periods endpoint returned an unexpected response."
            );
        }

        populateIndicators(indicators);
        populatePeriods(periods);

        connectionStatus.textContent = "Connected";

        dashboardInitialized = true;

        if (indicators.length === 0) {
            throw new Error(
                "No indicators are registered in the database."
            );
        }

        if (periods.length === 0) {
            renderHealthData([], "");
            renderCompleteness([]);

            showError(
                "No reporting periods are available. " +
                "Add demonstration records to view the dashboard."
            );

            return;
        }

        // Enable filters after initial loading is complete.
        periodSelect.disabled = false;
        indicatorSelect.disabled = false;

        await loadReports();

    } catch (error) {
        connectionStatus.textContent = "Connection failed";

        showError(
            `Unable to load dashboard: ${error.message}. ` +
            "Check that your FastAPI server is running."
        );

    } finally {
        dashboardLoading = false;

        refreshButton.disabled = false;
        refreshButton.textContent = "↻ Refresh data";

        if (dashboardInitialized) {
            periodSelect.disabled = false;
            indicatorSelect.disabled = false;
        }
    }
}


// DROPDOWN EVENTS
indicatorSelect.addEventListener("change", () => {
    if (dashboardInitialized) {
        loadReports();
    }
});

periodSelect.addEventListener("change", () => {
    if (dashboardInitialized) {
        loadReports();
    }
});


// REFRESH BUTTON
// Refresh data without reloading dropdown options.
refreshButton.addEventListener("click", async () => {
    if (!dashboardInitialized) return;

    refreshButton.disabled = true;
    refreshButton.textContent = "Loading...";

    try {
        await loadReports();
    } finally {
        refreshButton.disabled = false;
        refreshButton.textContent = "↻ Refresh data";
    }
});


// START APPLICATION
loadDashboard();
