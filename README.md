# NHIC Health Intelligence Platform

**Software Developer Technical Assessment**  
**National Health Intelligence Center (NHIC)**

## 1. Project Overview

The NHIC Health Intelligence Platform is a health data extraction, reporting API, and monitoring dashboard developed as part of the NHIC Software Developer Technical Assessment.

The application connects to DHIS2 to retrieve aggregate health indicator data, stores the extracted information in a relational database, exposes it through a REST API, and presents district-level reporting information through a web dashboard.

The solution consists of three components:

| Task | Component | Technology |
|---|---|---|
| Task 1 | DHIS2 data extraction and persistence | Python, Requests, SQLite |
| Task 2 | Health data REST API | FastAPI |
| Task 3 | Health Intelligence dashboard | HTML, CSS, JavaScript |

### Key Features

- DHIS2 REST API integration.
- Health indicator metadata retrieval.
- District-level organisation unit retrieval.
- Monthly reporting period selection.
- Automated data extraction and SQLite persistence.
- REST API for indicators and health data.
- District reporting completeness calculations.
- Reporting flag submission.
- Interactive dashboard with reporting filters.
- Automated testing with pytest.

---

## 2. Project Structure

```text
NHIC_Health_Intelligence_Assessment/
│
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
│
├── task1/
│   ├── extract.py
│   ├── schema.sql
│   └── test_extract.py
│
├── task2/
│   └── api/
│       ├── main.py
│       └── tests/
│
└── task3/
    ├── seed_demo_data.py
    └── frontend/
        ├── index.html
        ├── style.css
        └── script.js
```

The SQLite database is generated locally when the application initializes.

---

## 3. Requirements

Before running the application, ensure that the following are installed:

- Python 3.10 or later.
- pip package manager.
- A modern web browser.
- Internet connection for communication with the DHIS2 instance.

---

## 4. Installation and Configuration

### Step 1: Extract the ZIP archive

1. Locate `NHIC_Health_Intelligence_Assessment.zip`.
2. Right-click and select **Extract All**.
3. Open the extracted project folder.
4. Open PowerShell or a terminal inside the project folder.

Run all subsequent commands from the project root unless otherwise specified.

### Step 2: Create a virtual environment

Windows PowerShell:

```powershell
python -m venv venv
venv\Scripts\activate
```

Linux/macOS:

```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure environment variables

Create a `.env` file in the project root by copying `.env.example`.

Example configuration:

```env
DHIS2_BASE_URL=https://play.im.dhis2.org/dev/api
DHIS2_USERNAME=admin
DHIS2_PASSWORD=district
DB_PATH=health_intelligence.db
```

These are the public demonstration credentials used during development. Production deployments should use appropriately secured credentials.

---

# 5. Task 1 — DHIS2 Data Extraction Service

### Objective

Develop a Python service that connects to DHIS2, retrieves aggregate health indicator data, and stores the extracted records in a relational database.

### Selected Health Indicators

The following indicators were identified from the DHIS2 demo metadata:

| Indicator | Indicator ID | Code |
|---|---|---|
| ANC 1 Coverage | Uvn6LCg7dVU | IN_52486 |
| Measles Coverage <1y | FbKK4ofIv5R | IN_52494 |
| BCG Coverage <1y | FnYCr2EAzWS | IN_52493 |

### Extraction Process

The extraction service performs the following operations:

1. Establishes an authenticated connection to the DHIS2 REST API.
2. Retrieves health indicator metadata.
3. Retrieves district-level organisation unit information.
4. Supports pagination when retrieving organisation units.
5. Generates the latest 12 completed monthly reporting periods.
6. Requests aggregate analytics data using indicator, period, and organisation unit dimensions.
7. Handles network errors and unsuccessful API responses.
8. Stores successfully retrieved records in SQLite.

### Database Structure

The database contains the following tables:

| Table | Description |
|---|---|
| indicators | Stores health indicator metadata |
| organisation_units | Stores organisation unit information |
| health_data | Stores indicator values by organisation unit and reporting period |
| flags | Stores submitted reporting flags |

The database schema uses primary keys, foreign keys, uniqueness constraints, and indexes to support data integrity and efficient retrieval.

### Running the Extraction Service

From the project root:

```bash
python task1/extract.py
```

The service reads its configuration from environment variables, retrieves the available data, and saves the records to the configured SQLite database.

### Successful Extraction Results

On December 3, 2026, the DHIS2 extraction service completed successfully.

The execution results were:

| Metric | Result |
|---|---:|
| Districts retrieved | 13 |
| Health indicators processed | 3 |
| Monthly reporting periods | 12 |
| Health data records saved | 400 |
| Failed analytics requests | 0 |

The reporting periods covered December 2025 through November 2026.

Some indicator-period combinations returned no analytics data. Specifically, Measles Coverage and BCG Coverage returned no records for October and November 2026. These empty responses were handled without interrupting the extraction process.

The DHIS2 instance identifies itself as **DHIS 2 Demo - Sierra Leone**. Consequently, the extracted records originate from the demonstration environment and should not be interpreted as verified Liberian national health statistics.

---

# 6. Task 2 — REST API

### Objective

Develop a REST API that exposes health indicator information, stored health data, reporting completeness, and reporting flags.

The API was implemented using FastAPI.

### Starting the API

From the project root:

```bash
python -m uvicorn task2.api.main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

### Interactive API Documentation

Swagger UI:

```text
http://127.0.0.1:8000/docs
```

Alternative documentation:

```text
http://127.0.0.1:8000/redoc
```

### Implemented Endpoints

**1. Retrieve health indicators**

```http
GET /indicators
```

Returns available health indicators, including their names, codes, and programme areas.

Example:

```bash
curl http://127.0.0.1:8000/indicators
```

**2. Retrieve health data**

```http
GET /data?indicator=ANC%201%20Coverage&period=202601&level=district
```

Parameters:

| Parameter | Description |
|---|---|
| indicator | Health indicator name |
| period | Reporting period in YYYYMM format |
| level | district or national |

Example:

```bash
curl "http://127.0.0.1:8000/data?indicator=ANC%201%20Coverage&period=202601&level=district"
```

**3. Retrieve reporting completeness**

```http
GET /completeness?period=202601
```

Returns reporting completeness information for the selected period.

The calculation compares the number of reported indicators against the expected indicators.

Example:

```bash
curl "http://127.0.0.1:8000/completeness?period=202601"
```

**4. Submit a reporting flag**

```http
POST /flag
```

Accepts a JSON request containing the district, indicator, reporting period, and reason for flagging.

Example request body:

```json
{
  "district": "Test District A",
  "indicator": "ANC 1 Coverage",
  "period": "202601",
  "reason": "Reported value requires verification"
}
```

Example request:

```bash
curl -X POST http://127.0.0.1:8000/flag -H "Content-Type: application/json" -d "{\"district\":\"Test District A\",\"indicator\":\"ANC 1 Coverage\",\"period\":\"202601\",\"reason\":\"Reported value requires verification\"}"
```

**Additional dashboard endpoint**

```http
GET /periods
```

Returns available reporting periods for the dashboard's period selector.

### API Testing

Automated API tests cover the four main endpoints:

- Indicator retrieval.
- Health data retrieval.
- Reporting completeness.
- Reporting flag submission.

---

# 7. Task 3 — Health Intelligence Dashboard

### Objective

Develop a lightweight interface for monitoring health indicators and district reporting performance.

### Technology Choice

HTML, CSS, and vanilla JavaScript were selected to keep the dashboard lightweight and easy to run without requiring a frontend build system.

### Dashboard Features

**Health Overview**

Provides an overview of the health monitoring system.

**Registered Indicators**

Displays the number of available health indicators.

**Districts Monitored**

Displays the number of districts included in the reporting results.

**Average Completeness**

Displays average reporting completeness for the selected reporting period.

**Indicator Performance**

Displays district-level indicator results in a table.

**Reporting Completeness**

Displays district reporting percentages using progress bars.

Districts are visually distinguished according to the 80% reporting completeness threshold:

- At least 80%.
- Below 80%.

**Interactive Filters**

Users can select a reporting period and health indicator. The dashboard retrieves updated information from the API.

### Running the Dashboard

Keep the FastAPI server running.

Open a second terminal and navigate to:

```powershell
cd task3/frontend
```

Start the frontend server:

```bash
python -m http.server 5500
```

Open the dashboard:

```text
http://127.0.0.1:5500
```

The frontend communicates with the backend at:

```text
http://127.0.0.1:8000
```

Both servers must remain running while using the dashboard.

---

# 8. Demonstration Data

A separate script is provided to generate synthetic demonstration records for testing the dashboard and application components independently.

### Insert demonstration data

From the project root:

```bash
python task3/seed_demo_data.py
```

The script creates demonstration organisation units and sample health records.

### Clear demonstration data

```bash
python task3/seed_demo_data.py --clear
```

This removes the demonstration health records and demonstration organisation units while preserving indicator records and unrelated database records.

**Important:** Synthetic demonstration records are not actual health statistics. The successful DHIS2 extraction results are separate from these demonstration records.

---

# 9. Running Automated Tests

The project uses pytest.

From the project root:

```bash
python -m pytest -v
```

### Task 1 Tests

The extraction service tests cover:

1. Successful analytics response handling.
2. Empty analytics response handling.
3. Health data persistence.
4. Updating duplicate records.
5. Handling unavailable DHIS2 analytics infrastructure.

### Task 2 Tests

The API tests cover:

1. Indicator endpoint.
2. Health data endpoint.
3. Reporting completeness endpoint.
4. Reporting flag endpoint.

The automated tests are designed to verify core application functionality independently of the external DHIS2 service.

---

# 10. Known Limitations

1. **Missing indicator-period data:** Some indicator-period combinations returned no analytics records from the DHIS2 demonstration instance. These empty responses are handled by the extraction service.

2. **Demonstration environment:** The source instance identifies itself as DHIS 2 Demo - Sierra Leone. Its data should not be interpreted as verified Liberian national health statistics.

3. **Local execution:** The API, database, and frontend are configured for local execution.

4. **Production readiness:** Additional authentication, authorization, security controls, deployment configuration, and monitoring would be required before production use.

5. **External dependency:** Successful extraction depends on the availability and correct configuration of the target DHIS2 instance.

---

# 11. Security and Configuration

- DHIS2 credentials are configured through environment variables.
- The `.env` file should not be included in the submission ZIP.
- The `.env.example` file provides a configuration template.
- SQLite foreign key constraints help maintain relational data integrity.
- Production deployment should use secure credential management and appropriate access controls.

---

# 12. AI Assistance Disclosure

ChatGPT was used as a development assistant for technical guidance, code debugging, and documentation. All implementation, integration, and testing were reviewed and carried out as part of the project development process.

---

# 13. Conclusion

The NHIC Health Intelligence Platform demonstrates an end-to-end approach to health data integration and monitoring.

It combines a Python-based DHIS2 extraction service, SQLite relational database, FastAPI REST API, and a lightweight browser-based dashboard.

The successful extraction of 400 health data records across 13 districts, three indicators, and 12 monthly reporting periods demonstrates the data integration capability of the solution.

The project provides a foundation for health information integration, reporting completeness monitoring, and data quality workflows within a national health information environment.

---

**Project:** NHIC Health Intelligence Platform  
**Assessment:** Software Developer Technical Assessment  
**Institution:** National Health Intelligence Center (NHIC)  
**Backend:** Python / FastAPI  
**Database:** SQLite  
**Frontend:** HTML / CSS / JavaScript  
**Submission Format:** ZIP archive