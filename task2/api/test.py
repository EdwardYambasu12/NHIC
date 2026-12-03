
import sqlite3

import pytest

from fastapi.testclient import TestClient

from task2.api import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create a temporary database for API testing."""

    database_path = tmp_path / "test_health.db"

    monkeypatch.setattr(
        main,
        "DB_PATH",
        database_path
    )

    # Create tables using the actual Task 1 schema.
    from pathlib import Path

    project_root = Path(__file__).resolve().parents[2]

    schema_path = project_root / "task1" / "schema.sql"

    connection = sqlite3.connect(database_path)

    try:
        schema = schema_path.read_text(encoding="utf-8")
        connection.executescript(schema)

        # Insert test indicators.
        connection.executemany(
            """
            INSERT INTO indicators
                (id, name, code, programme_area)
            VALUES (?, ?, ?, ?)
            """,
            [
                (
                    "ANC001",
                    "ANC 1 Coverage",
                    "IN_52486",
                    "Maternal Health"
                ),
                (
                    "MEAS001",
                    "Measles Coverage <1y",
                    "IN_52494",
                    "Immunisation"
                ),
                (
                    "BCG001",
                    "BCG Coverage <1y",
                    "IN_52493",
                    "Immunisation"
                )
            ]
        )

        # Insert two districts and one national unit.
        connection.executemany(
            """
            INSERT INTO organisation_units
                (id, name, level, parent_id)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("DIST001", "Test District A", 2, None),
                ("DIST002", "Test District B", 2, None),
                ("NAT001", "Test National", 1, None)
            ]
        )

        # Insert sample health records.
        connection.executemany(
            """
            INSERT INTO health_data
                (
                    indicator_id,
                    organisation_unit_id,
                    period,
                    value
                )
            VALUES (?, ?, ?, ?)
            """,
            [
                ("ANC001", "DIST001", "202601", 75.5),
                ("MEAS001", "DIST001", "202601", 80.0),
                ("ANC001", "NAT001", "202601", 77.0)
            ]
        )

        connection.commit()

    finally:
        connection.close()

    return TestClient(main.app)


def test_get_indicators(client):
    """Verify that the API returns registered indicators."""

    response = client.get("/indicators")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 3
    assert data[0]["name"] == "ANC 1 Coverage"
    assert data[0]["code"] == "IN_52486"
    assert data[0]["programme_area"] == "Maternal Health"


def test_get_health_data(client):
    """Verify district-level health data retrieval."""

    response = client.get(
        "/data",
        params={
            "indicator": "ANC 1 Coverage",
            "period": "202601",
            "level": "district"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["indicator"] == "ANC 1 Coverage"
    assert data["period"] == "202601"
    assert data["level"] == "district"
    assert data["count"] == 1

    assert data["data"][0]["organisation_unit"] == (
        "Test District A"
    )

    assert data["data"][0]["value"] == 75.5


def test_get_completeness(client):
    """Verify reporting completeness calculations."""

    response = client.get(
        "/completeness",
        params={"period": "202601"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["expected_indicators"] == 3
    assert data["district_count"] == 2

    district_a = next(
        district
        for district in data["districts"]
        if district["district"] == "Test District A"
    )

    district_b = next(
        district
        for district in data["districts"]
        if district["district"] == "Test District B"
    )

    assert district_a["reported_indicators"] == 2
    assert district_a["completeness_percentage"] == 66.67
    assert district_a["status"] == "below_threshold"

    assert district_b["reported_indicators"] == 0
    assert district_b["completeness_percentage"] == 0.0
    assert district_b["status"] == "below_threshold"


def test_create_flag(client):
    """Verify that a data-quality flag can be created."""

    response = client.post(
        "/flag",
        json={
            "district": "Test District A",
            "indicator": "ANC 1 Coverage",
            "period": "202601",
            "reason": "Reported value requires verification."
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["message"] == (
        "Data-quality flag created successfully."
    )

    assert data["flag"]["district"] == "Test District A"
    assert data["flag"]["indicator"] == "ANC 1 Coverage"
    assert data["flag"]["period"] == "202601"

    # Verify that the flag was actually saved.
    connection = sqlite3.connect(main.DB_PATH)

    try:
        saved_flag = connection.execute(
            """
            SELECT district, indicator, period, reason
            FROM flags
            """
        ).fetchone()

    finally:
        connection.close()

    assert saved_flag == (
        "Test District A",
        "ANC 1 Coverage",
        "202601",
        "Reported value requires verification."
    )
