
import os
import sys
import time
import logging
import sqlite3
from pathlib import Path
from datetime import date, timedelta

import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv


# ---------------------------------------------------------
# PROJECT CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = os.getenv(
    "DHIS2_BASE_URL",
    "https://play.im.dhis2.org/dev/api"
).rstrip("/")

USERNAME = os.getenv("DHIS2_USERNAME", "admin")
PASSWORD = os.getenv("DHIS2_PASSWORD", "district")

DB_PATH = Path(
    os.getenv("DB_PATH", str(PROJECT_ROOT / "health_intelligence.db"))
)

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

PAGE_SIZE = int(os.getenv("PAGE_SIZE", "500"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))

DISTRICT_LEVEL = 2

# Indicators discovered from the DHIS2 demo metadata.
INDICATORS = [
    {
        "id": "Uvn6LCg7dVU",
        "name": "ANC 1 Coverage",
        "code": "IN_52486",
        "programme_area": "Maternal Health"
    },
    {
        "id": "FbKK4ofIv5R",
        "name": "Measles Coverage <1y",
        "code": "IN_52494",
        "programme_area": "Immunisation"
    },
    {
        "id": "FnYCr2EAzWS",
        "name": "BCG Coverage <1y",
        "code": "IN_52493",
        "programme_area": "Immunisation"
    }
]


# ---------------------------------------------------------
# LOGGING
# ---------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            PROJECT_ROOT / "extraction.log",
            encoding="utf-8"
        )
    ]
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# HTTP SESSION
# ---------------------------------------------------------

session = requests.Session()

session.auth = HTTPBasicAuth(USERNAME, PASSWORD)

session.headers.update({
    "Accept": "application/json"
})



class DHIS2Error(Exception):
    """Raised when a DHIS2 request or extraction fails."""


class DHIS2AnalyticsUnavailable(DHIS2Error):
    """Raised when DHIS2 analytics infrastructure is unavailable."""



def dhis2_get(endpoint, params=None):
    """
    Send a GET request to the DHIS2 API.

    Retries temporary server and network errors.
    Identifies unavailable analytics infrastructure separately.
    """

    url = f"{BASE_URL.rstrip('/')}/{endpoint.lstrip('/')}"

    for attempt in range(1, MAX_RETRIES + 1):

        try:
            response = session.get(
                url,
                params=params,
                auth=HTTPBasicAuth(USERNAME, PASSWORD),
                timeout=REQUEST_TIMEOUT
            )

            # Handle analytics infrastructure failure.
            if response.status_code == 409:

                try:
                    error_data = response.json()
                except ValueError:
                    error_data = {}

                if error_data.get("errorCode") == "E7144":
                    raise DHIS2AnalyticsUnavailable(
                        "DHIS2 analytics tables are unavailable. "
                        "The analytics infrastructure needs to be restored."
                    )

            # Retry temporary server errors.
            if response.status_code >= 500:

                if attempt < MAX_RETRIES:
                    wait_time = 2 ** attempt

                    logging.warning(
                        "DHIS2 server error %s. Retrying in %s seconds...",
                        response.status_code,
                        wait_time
                    )

                    time.sleep(wait_time)
                    continue

                raise DHIS2Error(
                    f"DHIS2 server error: HTTP {response.status_code}"
                )

            # Handle other HTTP errors.
            if response.status_code >= 400:
                raise DHIS2Error(
                    f"DHIS2 request failed: "
                    f"HTTP {response.status_code} - {response.text}"
                )

            return response.json()

        except DHIS2AnalyticsUnavailable:
            raise

        except requests.exceptions.RequestException as error:

            if attempt < MAX_RETRIES:
                wait_time = 2 ** attempt

                logging.warning(
                    "Network error: %s. Retrying in %s seconds...",
                    error,
                    wait_time
                )

                time.sleep(wait_time)
                continue

            raise DHIS2Error(
                f"DHIS2 connection failed: {error}"
            ) from error

    raise DHIS2Error(
        "DHIS2 request failed after maximum retries."
    )


# ---------------------------------------------------------
# DATABASE
# ---------------------------------------------------------

def get_connection():
    """Create a SQLite connection with foreign keys enabled."""

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database():
    """Create database tables and register selected indicators."""

    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(
            f"Database schema not found: {SCHEMA_PATH}"
        )

    connection = get_connection()

    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as file:
            connection.executescript(file.read())

        for indicator in INDICATORS:
            connection.execute(
                """
                INSERT INTO indicators
                    (id, name, code, programme_area)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    code = excluded.code,
                    programme_area = excluded.programme_area
                """,
                (
                    indicator["id"],
                    indicator["name"],
                    indicator["code"],
                    indicator["programme_area"]
                )
            )

        connection.commit()

        logger.info("Database initialized successfully.")

    finally:
        connection.close()


# ---------------------------------------------------------
# REPORTING PERIODS
# ---------------------------------------------------------

def generate_periods(number_of_months=12):
    """
    Generate the last 12 completed monthly periods.

    Example: If the current month is December 2026,
    the generated periods run from December 2025
    through November 2026.
    """

    today = date.today()

    # Start with the first day of the current month.
    current_month = today.replace(day=1)

    periods = []

    for _ in range(number_of_months):

        last_day_previous_month = current_month - timedelta(days=1)

        periods.append(last_day_previous_month.strftime("%Y%m"))

        current_month = last_day_previous_month.replace(day=1)

    return list(reversed(periods))


# ---------------------------------------------------------
# ORGANISATION UNIT EXTRACTION
# ---------------------------------------------------------

def fetch_districts():
    """
    Retrieve district-level organisation units.

    DHIS2 organisation unit metadata supports normal
    page-based pagination. Continue until all pages
    have been retrieved.
    """

    logger.info("Fetching district organisation units...")

    districts = []

    page = 1
    page_count = None

    while True:

        params = {
            "filter": f"level:eq:{DISTRICT_LEVEL}",
            "fields": "id,name,level,parent[id]",
            "paging": "true",
            "page": page,
            "pageSize": PAGE_SIZE,
            "order": "name:asc"
        }

        result = dhis2_get(
            "organisationUnits",
            params=params
        )

        page_items = result.get("organisationUnits", [])

        pager = result.get("pager", {})

        if page_count is None:
            page_count = pager.get("pageCount")

        if not page_items:
            break

        districts.extend(page_items)

        logger.info(
            "Retrieved district page %s (%s units)",
            page,
            len(page_items)
        )

        if page_count is not None and page >= page_count:
            break

        if len(page_items) < PAGE_SIZE:
            break

        page += 1

    if not districts:
        raise DHIS2Error(
            "No district organisation units were returned."
        )

    # Store organisation units in SQLite.
    connection = get_connection()

    try:
        for district in districts:

            parent = district.get("parent") or {}

            connection.execute(
                """
                INSERT INTO organisation_units
                    (id, name, level, parent_id)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    level = excluded.level,
                    parent_id = excluded.parent_id
                """,
                (
                    district["id"],
                    district["name"],
                    district["level"],
                    parent.get("id")
                )
            )

        connection.commit()

    finally:
        connection.close()

    logger.info("Total districts retrieved: %s", len(districts))

    return districts


# ---------------------------------------------------------
# ANALYTICS EXTRACTION
# ---------------------------------------------------------

def fetch_analytics(indicator_id, period):
    """
    Retrieve aggregate analytics for one indicator
    and one monthly period.

    Requests are split by indicator and month to keep
    each response manageable.

    The standard aggregate Analytics endpoint is not
    treated as a page/pageSize endpoint.
    """

    params = [
        ("dimension", f"dx:{indicator_id}"),
        ("dimension", f"pe:{period}"),
        ("dimension", "ou:LEVEL-2"),
        ("hierarchyMeta", "true"),
        ("skipMeta", "false")
    ]

    result = dhis2_get(
        "analytics",
        params=params
    )

    headers = result.get("headers", [])
    rows = result.get("rows", [])

    if not rows:
        logger.info(
            "No analytics data for indicator %s, period %s",
            indicator_id,
            period
        )

        return []

    # Map column names to their positions rather than
    # assuming a fixed column order.
    column_positions = {
        header.get("name"): index
        for index, header in enumerate(headers)
    }

    required_columns = {"dx", "pe", "ou", "value"}

    if not required_columns.issubset(column_positions):
        raise DHIS2Error(
            "Unexpected analytics response format. "
            f"Received headers: {headers}"
        )

    extracted_rows = []

    for row in rows:

        try:
            extracted_rows.append({
                "indicator_id": row[column_positions["dx"]],
                "period": row[column_positions["pe"]],
                "organisation_unit_id": row[column_positions["ou"]],
                "value": float(row[column_positions["value"]])
            })

        except (IndexError, TypeError, ValueError) as exc:

            logger.warning(
                "Skipping malformed analytics row %s: %s",
                row,
                exc
            )

    return extracted_rows


# ---------------------------------------------------------
# SAVE HEALTH DATA
# ---------------------------------------------------------

def store_health_data(rows, district_ids):
    """Insert or update extracted health data."""

    if not rows:
        return 0

    saved_count = 0

    connection = get_connection()

    try:

        for row in rows:

            organisation_unit_id = row["organisation_unit_id"]

            # Only retain district-level records.
            if organisation_unit_id not in district_ids:
                continue

            connection.execute(
                """
                INSERT INTO health_data (
                    indicator_id,
                    organisation_unit_id,
                    period,
                    value
                )
                VALUES (?, ?, ?, ?)

                ON CONFLICT(
                    indicator_id,
                    organisation_unit_id,
                    period
                )
                DO UPDATE SET
                    value = excluded.value,
                    last_updated = CURRENT_TIMESTAMP
                """,
                (
                    row["indicator_id"],
                    organisation_unit_id,
                    row["period"],
                    row["value"]
                )
            )

            saved_count += 1

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

    return saved_count


# ---------------------------------------------------------
# MAIN EXTRACTION PROCESS
# ---------------------------------------------------------

def extract():

    logger.info("Starting DHIS2 health data extraction.")

    initialize_database()

    districts = fetch_districts()

    district_ids = {
        district["id"]
        for district in districts
    }

    periods = generate_periods(12)

    total_saved = 0
    failed_requests = 0

    logger.info("Periods selected: %s", periods)

    logger.info(
        "Indicators selected: %s",
        len(INDICATORS)
    )

    for indicator in INDICATORS:

        logger.info(
            "Processing indicator: %s",
            indicator["name"]
        )

        for period in periods:

            logger.info(
                "Fetching %s for %s",
                indicator["name"],
                period
            )

            try:

                rows = fetch_analytics(
                    indicator["id"],
                    period
                )

                saved = store_health_data(
                    rows,
                    district_ids
                )

                total_saved += saved

                logger.info(
                    "Saved %s records for %s (%s)",
                    saved,
                    indicator["name"],
                    period
                )

            except DHIS2Error as exc:

                failed_requests += 1

                logger.error(
                    "Extraction failed for %s, period %s: %s",
                    indicator["name"],
                    period,
                    exc
                )

                # Continue with other indicators and periods.
                continue

    logger.info("----------------------------------")
    logger.info("EXTRACTION SUMMARY")
    logger.info("Districts: %s", len(districts))
    logger.info("Indicators: %s", len(INDICATORS))
    logger.info("Periods: %s", len(periods))
    logger.info("Records saved: %s", total_saved)
    logger.info("Failed analytics requests: %s", failed_requests)
    logger.info("----------------------------------")

    if failed_requests:
        logger.warning(
            "Extraction completed with errors. "
            "Review extraction.log and the README."
        )

    elif total_saved == 0:
        logger.warning(
            "No health records were returned by DHIS2."
        )

    else:
        logger.info("Extraction completed successfully.")


# ---------------------------------------------------------
# ENTRY POINT
# ---------------------------------------------------------

if __name__ == "__main__":

    try:
        extract()

    except (DHIS2Error, FileNotFoundError, sqlite3.Error) as exc:

        logger.critical(
            "Extraction could not complete: %s",
            exc
        )

        sys.exit(1)
