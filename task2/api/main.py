
import os
import re
import sqlite3

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from fastapi.middleware.cors import CORSMiddleware


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DB_PATH = Path(
    os.getenv(
        "DB_PATH",
        PROJECT_ROOT / "health_intelligence.db"
    )
)


# --------------------------------------------------
# APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="Health Intelligence API",
    description=(
        "API for accessing health indicators, "
        "district health data, reporting completeness "
        "and data-quality flags."
    ),
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "null"
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def get_connection():
    """Create a connection to the SQLite database."""

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# --------------------------------------------------
# VALIDATION HELPERS
# --------------------------------------------------

def validate_period(period: str):
    """Validate a DHIS2 monthly period in YYYYMM format."""

    if not re.fullmatch(r"\d{6}", period):
        raise HTTPException(
            status_code=422,
            detail="Period must use YYYYMM format."
        )

    month = int(period[4:6])

    if month < 1 or month > 12:
        raise HTTPException(
            status_code=422,
            detail="Month must be between 01 and 12."
        )


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class FlagRequest(BaseModel):
    district: str = Field(min_length=1)
    indicator: str = Field(min_length=1)
    period: str = Field(min_length=6, max_length=6)
    reason: str = Field(min_length=1)


# --------------------------------------------------
# 1. GET /indicators
# --------------------------------------------------

@app.get("/indicators")
def get_indicators():
    """Return all registered health indicators."""

    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT
                id,
                name,
                code,
                programme_area
            FROM indicators
            ORDER BY name
            """
        ).fetchall()

        return [
            {
                "id": row["id"],
                "name": row["name"],
                "code": row["code"],
                "programme_area": row["programme_area"]
            }
            for row in rows
        ]

    finally:
        connection.close()


# --------------------------------------------------
# 2. GET /data
# --------------------------------------------------

@app.get("/data")
def get_health_data(
    indicator: str = Query(min_length=1),
    period: str = Query(min_length=6, max_length=6),
    level: Literal["district", "national"] = "district"
):
    """
    Retrieve health data for an indicator and period.

    District means organisation unit level 2.
    National means organisation unit level 1.
    """

    validate_period(period)

    connection = get_connection()

    try:
        indicator_record = connection.execute(
            """
            SELECT id, name
            FROM indicators
            WHERE LOWER(name) = LOWER(?)
            """,
            (indicator.strip(),)
        ).fetchone()

        if indicator_record is None:
            raise HTTPException(
                status_code=404,
                detail="Indicator not found."
            )

        organisation_level = (
            2 if level == "district" else 1
        )

        rows = connection.execute(
            """
            SELECT
                i.name AS indicator,
                i.code AS indicator_code,
                ou.id AS organisation_unit_id,
                ou.name AS district,
                ou.level AS organisation_level,
                hd.period,
                hd.value,
                hd.last_updated

            FROM health_data hd

            JOIN indicators i
                ON i.id = hd.indicator_id

            JOIN organisation_units ou
                ON ou.id = hd.organisation_unit_id

            WHERE hd.indicator_id = ?
              AND hd.period = ?
              AND ou.level = ?

            ORDER BY ou.name
            """,
            (
                indicator_record["id"],
                period,
                organisation_level
            )
        ).fetchall()

        return {
            "indicator": indicator_record["name"],
            "period": period,
            "level": level,
            "count": len(rows),
            "data": [
                {
                    "organisation_unit_id": row["organisation_unit_id"],
                    "organisation_unit": row["district"],
                    "value": row["value"],
                    "last_updated": row["last_updated"]
                }
                for row in rows
            ]
        }

    finally:
        connection.close()


# --------------------------------------------------
# 3. GET /completeness
# --------------------------------------------------

@app.get("/completeness")
def get_completeness(
    period: str = Query(min_length=6, max_length=6)
):
    """
    Calculate reporting completeness for every district.

    Completeness is based on the number of distinct
    indicators reported compared with the number of
    registered indicators in the database.
    """

    validate_period(period)

    connection = get_connection()

    try:
        expected_indicators = connection.execute(
            """
            SELECT COUNT(*)
            FROM indicators
            """
        ).fetchone()[0]

        districts = connection.execute(
            """
            SELECT
                ou.id,
                ou.name,

                COUNT(DISTINCT hd.indicator_id)
                    AS reported_indicators

            FROM organisation_units ou

            LEFT JOIN health_data hd
                ON hd.organisation_unit_id = ou.id
                AND hd.period = ?

            WHERE ou.level = 2

            GROUP BY ou.id, ou.name

            ORDER BY ou.name
            """,
            (period,)
        ).fetchall()

        results = []

        for district in districts:

            reported = district["reported_indicators"]

            if expected_indicators > 0:
                percentage = (
                    reported / expected_indicators
                ) * 100
            else:
                percentage = 0

            results.append(
                {
                    "district_id": district["id"],
                    "district": district["name"],
                    "reported_indicators": reported,
                    "expected_indicators": expected_indicators,
                    "completeness_percentage": round(
                        percentage,
                        2
                    ),
                    "status": (
                        "complete"
                        if percentage >= 80
                        else "below_threshold"
                    )
                }
            )

        return {
            "period": period,
            "expected_indicators": expected_indicators,
            "district_count": len(results),
            "districts": results
        }

    finally:
        connection.close()


# --------------------------------------------------
# 4. POST /flag
# --------------------------------------------------

@app.post("/flag", status_code=201)
def create_flag(flag: FlagRequest):
    """Save a data-quality flag."""

    district_name = flag.district.strip()
    indicator_name = flag.indicator.strip()
    reason = flag.reason.strip()

    if not district_name or not indicator_name or not reason:
        raise HTTPException(
            status_code=422,
            detail="District, indicator and reason cannot be empty."
        )

    validate_period(flag.period)

    connection = get_connection()

    try:
        district = connection.execute(
            """
            SELECT id, name
            FROM organisation_units
            WHERE LOWER(name) = LOWER(?)
              AND level = 2
            """,
            (district_name,)
        ).fetchone()

        if district is None:
            raise HTTPException(
                status_code=404,
                detail="District not found."
            )

        indicator = connection.execute(
            """
            SELECT id, name
            FROM indicators
            WHERE LOWER(name) = LOWER(?)
            """,
            (indicator_name,)
        ).fetchone()

        if indicator is None:
            raise HTTPException(
                status_code=404,
                detail="Indicator not found."
            )

        cursor = connection.execute(
            """
            INSERT INTO flags (
                district,
                indicator,
                period,
                reason
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                district["name"],
                indicator["name"],
                flag.period,
                reason
            )
        )

        connection.commit()

        return {
            "message": "Data-quality flag created successfully.",
            "flag": {
                "id": cursor.lastrowid,
                "district": district["name"],
                "indicator": indicator["name"],
                "period": flag.period,
                "reason": reason
            }
        }

    finally:
        connection.close()


# --------------------------------------------------
# FETCH LATEST AVAILABLE PERIODS AUTMATICALLY
# --------------------------------------------------
@app.get("/periods")
def get_periods():
    """Return available reporting periods in descending order."""

    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT DISTINCT period
            FROM health_data
            ORDER BY period DESC
            """
        ).fetchall()

        return {
            "periods": [row["period"] for row in rows]
        }

    finally:
        connection.close()

# --------------------------------------------------
# ROOT ENDPOINT
# --------------------------------------------------

@app.get("/")
def root():
    return {
        "message": "Health Intelligence API is running.",
        "documentation": "/docs"
    }
