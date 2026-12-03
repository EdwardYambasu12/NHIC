# NHIC Health Intelligence Platform

## NHIC Software Developer Technical Assessment

**Project:** Health Intelligence Platform  
**Technology:** Python, FastAPI, SQLite, HTML, CSS, JavaScript  
**Data Source:** DHIS2 Demo Instance

---

## 1. Project Overview

The NHIC Health Intelligence Platform is a health data extraction, management, API, and visualization solution developed as part of the NHIC Software Developer Technical Assessment.

The platform retrieves aggregate health indicator data from a DHIS2 instance, stores the extracted information in an SQLite database, exposes the data through REST API endpoints, and presents health indicators through a web-based dashboard.

The solution is organized into three main tasks:

- **Task 1:** DHIS2 data extraction and database storage.
- **Task 2:** REST API development using FastAPI.
- **Task 3:** Health Intelligence Dashboard.

## 2. Technologies Used

- Python
- FastAPI
- SQLite
- Requests
- HTML
- CSS
- JavaScript
- Pytest
- Uvicorn
- python-dotenv

## 3. Project Structure

```text
nhic-health-intelligence/
│
├── task1/
│   ├── extract.py
│   └── test_extract.py
│
├── task2/
│   └── api/
│       └── main.py
│
├── task3/
│   ├── frontend/
│   │   ├── index.html
│   │   ├── style.css
│   │   └── script.js
│   │
│   └── seed_demo_data.py
│
├── tests/
│
├── README.md
├── requirements.txt
├── .env.example
└── .gitignore
```

*The structure above represents the main project components. Additional supporting files may be present.*

## 4. Installation and Setup

### Requirements

- Python 3.10 or later
- pip
- Internet connection for DHIS2 data extraction

### Step 1: Clone the repository

```bash
git clone https://github.com/EdwardYambasu12/NHIC.git
cd NHIC
```

### Step 2: Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### Step 3: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure environment variables

Create a `.env` file in the project root using `.env.example` as a template.

Example configuration:

```env
DHIS2_BASE_URL=https://play.im.dhis2.org/dev/api
DHIS2_USERNAME=admin
DHIS2_PASSWORD=district
DB_PATH=health_intelligence.db
```

The credentials above are for the public DHIS2 demonstration environment, not a production system.

## 5. Task 1 – DHIS2 Data Extraction

The extraction service retrieves aggregate health indicator data from DHIS2 and stores the results in SQLite.

### Indicators

| Indicator | DHIS2 Indicator ID | Code |
|---|---|---|
| ANC 1 Coverage | Uvn6LCg7dVU | IN_52486 |
| Measles Coverage <1y | FbKK4ofIv5R | IN_52494 |
| BCG Coverage <1y | FnYCr2EAzWS | IN_52493 |

### Extraction features

- Retrieves district organisation units.
- Extracts monthly indicator data.
- Processes 12 reporting periods.
- Handles paginated organisation-unit responses.
- Stores extracted records in SQLite.
- Handles empty analytics responses.
- Handles unsuccessful HTTP requests.
- Supports environment-based configuration.

### Run the extraction

From the project root:

```bash
python task1/extract.py
```

### Successful extraction results

The successful extraction run produced the following results:

| Metric | Result |
|---|---:|
| Districts retrieved | 13 |
| Indicators processed | 3 |
| Reporting periods | 12 |
| Records saved | 400 |
| Failed analytics requests | 0 |

The reporting periods covered December 2025 through November 2026.

**Data availability note:** Measles and BCG analytics returned no records for October and November 2026. These empty responses were handled without being counted as failed requests.

The DHIS2 demonstration instance identifies itself as a Sierra Leone demo environment. Therefore, the extracted records should not be interpreted as verified Liberian national health statistics.

## 6. Task 2 – REST API

The project uses FastAPI to expose the stored health data through REST endpoints.

### Available endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/indicators` | Retrieves available indicators |
| GET | `/data` | Retrieves health data by indicator and period |
| GET | `/completeness` | Retrieves reporting completeness |
| POST | `/flag` | Submits a data-quality flag |
| GET | `/periods` | Retrieves available reporting periods |

### Run the API

From the project root:

```bash
python -m uvicorn task2.api.main:app --reload
```

The API runs locally at:

```text
http://127.0.0.1:8000
```

### API documentation

FastAPI automatically provides interactive API documentation.

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## 7. Task 3 – Health Intelligence Dashboard

The frontend provides a web-based interface for viewing and exploring health indicator information.

### Dashboard capabilities

- Health indicator selection.
- Reporting-period filtering.
- District-level health data presentation.
- Reporting completeness monitoring.
- Identification of districts with reporting completeness above or below 80%.
- Integration with the REST API.

### Run the frontend

Start the API first.

Then open another terminal:

```bash
cd task3/frontend
python -m http.server 5500
```

Open the dashboard:

```text
http://127.0.0.1:5500
```

The dashboard communicates with the backend API running at:

```text
http://127.0.0.1:8000
```

## 8. Demo Data

The project includes a script for inserting synthetic demonstration records to support dashboard testing.

From the project root:

```bash
python task3/seed_demo_data.py
```

To remove the synthetic demonstration records:

```bash
python task3/seed_demo_data.py --clear
```

Synthetic demonstration records should not be confused with records extracted from DHIS2.

## 9. Testing

The project uses Pytest for automated testing.

Run the tests from the project root:

```bash
python -m pytest -v
```

The Task 1 tests cover:

- Successful analytics extraction.
- Empty analytics responses.
- Database storage.
- Duplicate record updates.
- Analytics service errors.

## 10. Limitations and Considerations

1. **Demo data source:** The configured DHIS2 instance is a Sierra Leone demonstration environment, not a verified Liberian national health database.
2. **Data availability:** Some indicator-period combinations returned empty analytics responses.
3. **Local deployment:** The application is configured for local development and testing.
4. **Production readiness:** A production deployment would require additional security, authentication, infrastructure, monitoring, and operational configuration.

## 11. AI Assistance Disclosure

ChatGPT was used as a development assistant for technical guidance, code debugging, and documentation. The implementation, integration, and testing were reviewed and carried out as part of the project development process.

## 12. Conclusion

The NHIC Health Intelligence Platform demonstrates an end-to-end approach to health data extraction, database management, REST API development, and dashboard visualization.

The project brings together the three assessment components into one integrated solution and demonstrates practical software development skills relevant to health information systems.

---

**Developed for the