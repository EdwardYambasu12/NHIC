
import sqlite3
import pytest

from task1 import extract as extractor


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated temporary database for testing."""

    database_path = tmp_path / "test_health.db"

    monkeypatch.setattr(
        extractor,
        "DB_PATH",
        database_path
    )

    extractor.initialize_database()

    # Insert a district required by the health_data foreign key.
    connection = sqlite3.connect(database_path)

    try:
        connection.execute(
            """
            INSERT INTO organisation_units
                (id, name, level, parent_id)
            VALUES (?, ?, ?, ?)
            """,
            (
                "district001",
                "Test District",
                2,
                None
            )
        )

        connection.commit()

    finally:
        connection.close()

    return database_path


def test_fetch_analytics_success(monkeypatch):
    """Verify that valid DHIS2 analytics data is parsed."""

    mock_response = {
        "headers": [
            {"name": "dx"},
            {"name": "pe"},
            {"name": "ou"},
            {"name": "value"}
        ],
        "rows": [
            [
                "Uvn6LCg7dVU",
                "202601",
                "district001",
                "75.5"
            ]
        ]
    }

    monkeypatch.setattr(
        extractor,
        "dhis2_get",
        lambda endpoint, params=None: mock_response
    )

    result = extractor.fetch_analytics(
        "Uvn6LCg7dVU",
        "202601"
    )

    assert len(result) == 1
    assert result[0]["indicator_id"] == "Uvn6LCg7dVU"
    assert result[0]["period"] == "202601"
    assert result[0]["organisation_unit_id"] == "district001"
    assert result[0]["value"] == 75.5


def test_fetch_analytics_empty_response(monkeypatch):
    """Verify that an empty response returns an empty list."""

    mock_response = {
        "headers": [
            {"name": "dx"},
            {"name": "pe"},
            {"name": "ou"},
            {"name": "value"}
        ],
        "rows": []
    }

    monkeypatch.setattr(
        extractor,
        "dhis2_get",
        lambda endpoint, params=None: mock_response
    )

    result = extractor.fetch_analytics(
        "Uvn6LCg7dVU",
        "202601"
    )

    assert result == []


def test_store_health_data(test_database):
    """Verify that valid records are saved to SQLite."""

    district_id = "district001"

    rows = [
        {
            "indicator_id": "Uvn6LCg7dVU",
            "organisation_unit_id": district_id,
            "period": "202601",
            "value": 75.5
        }
    ]

    saved_count = extractor.store_health_data(
        rows,
        {district_id}
    )

    assert saved_count == 1

    connection = sqlite3.connect(test_database)

    try:
        result = connection.execute(
            """
            SELECT
                indicator_id,
                organisation_unit_id,
                period,
                value
            FROM health_data
            """
        ).fetchone()

    finally:
        connection.close()

    assert result == (
        "Uvn6LCg7dVU",
        district_id,
        "202601",
        75.5
    )


def test_duplicate_records_are_updated(test_database):
    """Verify that duplicate records update existing values."""

    district_id = "district001"

    first_record = {
        "indicator_id": "Uvn6LCg7dVU",
        "organisation_unit_id": district_id,
        "period": "202601",
        "value": 70.0
    }

    updated_record = {
        **first_record,
        "value": 85.0
    }

    extractor.store_health_data(
        [first_record],
        {district_id}
    )

    extractor.store_health_data(
        [updated_record],
        {district_id}
    )

    connection = sqlite3.connect(test_database)

    try:
        count = connection.execute(
            "SELECT COUNT(*) FROM health_data"
        ).fetchone()[0]

        value = connection.execute(
            "SELECT value FROM health_data"
        ).fetchone()[0]

    finally:
        connection.close()

    assert count == 1
    assert value == 85.0


def test_analytics_unavailable_error(monkeypatch):
    """Verify that DHIS2 E7144 is identified correctly."""

    class MockResponse:

        status_code = 409
        text = "Analytics table does not exist"

        def json(self):
            return {
                "errorCode": "E7144",
                "message": "Referenced analytics table does not exist"
            }

    monkeypatch.setattr(
        extractor.session,
        "get",
        lambda *args, **kwargs: MockResponse()
    )

    with pytest.raises(
        extractor.DHIS2AnalyticsUnavailable
    ):
        extractor.dhis2_get("analytics")
