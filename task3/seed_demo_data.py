
import argparse
import os
import sqlite3

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DB_PATH = Path(
    os.getenv(
        "DB_PATH",
        PROJECT_ROOT / "health_intelligence.db"
    )
)

DEMO_DISTRICT_IDS = (
    "DEMO_DIST001",
    "DEMO_DIST002",
    "DEMO_NAT001"
)


def seed_demo_data(connection):
    """Insert synthetic demonstration records."""

    indicators = [
        (
            "Uvn6LCg7dVU",
            "ANC 1 Coverage",
            "IN_52486",
            "Maternal Health"
        ),
        (
            "FbKK4ofIv5R",
            "Measles Coverage <1y",
            "IN_52494",
            "Immunisation"
        ),
        (
            "FnYCr2EAzWS",
            "BCG Coverage <1y",
            "IN_52493",
            "Immunisation"
        )
    ]

    districts = [
        ("DEMO_DIST001", "Test District A", 2, None),
        ("DEMO_DIST002", "Test District B", 2, None),
        ("DEMO_NAT001", "Test National", 1, None)
    ]

    health_records = [
        ("Uvn6LCg7dVU", "DEMO_DIST001", "202601", 75.5),
        ("FbKK4ofIv5R", "DEMO_DIST001", "202601", 80.0),
        ("FnYCr2EAzWS", "DEMO_DIST001", "202601", 90.0),
        ("Uvn6LCg7dVU", "DEMO_NAT001", "202601", 77.0)
    ]

    connection.execute("PRAGMA foreign_keys = ON")

    connection.executemany(
        """
        INSERT OR IGNORE INTO indicators
            (id, name, code, programme_area)
        VALUES (?, ?, ?, ?)
        """,
        indicators
    )

    connection.executemany(
        """
        INSERT OR IGNORE INTO organisation_units
            (id, name, level, parent_id)
        VALUES (?, ?, ?, ?)
        """,
        districts
    )

    connection.executemany(
        """
        INSERT INTO health_data
            (indicator_id, organisation_unit_id, period, value)
        VALUES (?, ?, ?, ?)

        ON CONFLICT(indicator_id, organisation_unit_id, period)
        DO UPDATE SET
            value = excluded.value,
            last_updated = CURRENT_TIMESTAMP
        """,
        health_records
    )

    connection.commit()

    print("Demonstration data inserted successfully.")
    print("Reporting period: 202601")
    print("Demo districts: Test District A and Test District B")


def clear_demo_data(connection):
    """
    Remove only records belonging to this demo dataset.

    Registered indicators are retained because they are also
    part of the application's indicator catalogue.
    """

    connection.execute("PRAGMA foreign_keys = ON")

    placeholders = ", ".join("?" for _ in DEMO_DISTRICT_IDS)

    connection.execute(
        f"""
        DELETE FROM health_data
        WHERE organisation_unit_id IN ({placeholders})
        """,
        DEMO_DISTRICT_IDS
    )

    connection.execute(
        f"""
        DELETE FROM organisation_units
        WHERE id IN ({placeholders})
        """,
        DEMO_DISTRICT_IDS
    )

    connection.commit()

    print("Demonstration health records removed.")
    print("Demonstration organisation units removed.")
    print("Registered indicators were retained.")


def main():
    parser = argparse.ArgumentParser(
        description="Manage synthetic Health Intelligence demo data."
    )

    parser.add_argument(
        "--clear",
        action="store_true",
        help="Remove the synthetic demonstration records."
    )

    args = parser.parse_args()

    if not DB_PATH.exists():
        raise SystemExit(
            f"Database not found: {DB_PATH}. "
            "Run the Task 1 database initialization first."
        )

    connection = sqlite3.connect(DB_PATH)

    try:
        if args.clear:
            clear_demo_data(connection)
        else:
            seed_demo_data(connection)

    except sqlite3.Error as error:
        connection.rollback()
        raise SystemExit(
            f"Database operation failed: {error}"
        )

    finally:
        connection.close()


if __name__ == "__main__":
    main()
