
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS indicators (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    code TEXT,
    programme_area TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS organisation_units (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    level INTEGER NOT NULL,
    parent_id TEXT
);

CREATE TABLE IF NOT EXISTS health_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    indicator_id TEXT NOT NULL,
    organisation_unit_id TEXT NOT NULL,
    period TEXT NOT NULL,
    value REAL NOT NULL,
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (indicator_id) REFERENCES indicators(id),
    FOREIGN KEY (organisation_unit_id)
        REFERENCES organisation_units(id),

    UNIQUE(indicator_id, organisation_unit_id, period)
);

CREATE TABLE IF NOT EXISTS flags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    district TEXT NOT NULL,
    indicator TEXT NOT NULL,
    period TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_health_data_period
ON health_data(period);

CREATE INDEX IF NOT EXISTS idx_health_data_indicator
ON health_data(indicator_id);

CREATE INDEX IF NOT EXISTS idx_health_data_org_unit
ON health_data(organisation_unit_id);
