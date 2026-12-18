PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    username TEXT UNIQUE NOT NULL,
    pin_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('developer', 'admin', 'operator', 'viewer')),
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS vehicles (
    id TEXT PRIMARY KEY,
    session TEXT NOT NULL DEFAULT '2026-27',
    code TEXT NOT NULL,
    reg_no TEXT NOT NULL,
    route TEXT NOT NULL,
    driver TEXT NOT NULL,
    phone TEXT DEFAULT '',
    helper TEXT DEFAULT '',
    capacity INTEGER NOT NULL DEFAULT 35,
    stations_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS students (
    id TEXT PRIMARY KEY,
    session TEXT NOT NULL DEFAULT '2026-27',
    admission_no TEXT NOT NULL,
    name TEXT NOT NULL,
    father_name TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    class_name TEXT NOT NULL,
    bus_id TEXT,
    station TEXT NOT NULL,
    monthly_fee REAL NOT NULL DEFAULT 0,
    route_type TEXT DEFAULT 'आना-जाना',
    joining_date TEXT DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (bus_id) REFERENCES vehicles(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS payments (
    id TEXT PRIMARY KEY,
    session TEXT NOT NULL DEFAULT '2026-27',
    receipt_no TEXT UNIQUE NOT NULL,
    student_id TEXT,
    month TEXT NOT NULL,
    amount REAL NOT NULL,
    date TEXT NOT NULL,
    mode TEXT NOT NULL,
    remarks TEXT DEFAULT '',
    collected_by TEXT NOT NULL,
    collected_by_id TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE SET NULL,
    FOREIGN KEY (collected_by_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_vehicles_session ON vehicles(session);
CREATE INDEX IF NOT EXISTS idx_students_session ON students(session);
CREATE INDEX IF NOT EXISTS idx_students_bus ON students(bus_id);
CREATE INDEX IF NOT EXISTS idx_students_station ON students(station);
CREATE INDEX IF NOT EXISTS idx_payments_session ON payments(session);
CREATE INDEX IF NOT EXISTS idx_payments_date ON payments(date);
CREATE INDEX IF NOT EXISTS idx_payments_month ON payments(month);
CREATE INDEX IF NOT EXISTS idx_payments_student ON payments(student_id);
