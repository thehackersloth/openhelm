-- OpenHelm Voyage Database Schema
-- Ship's log, maintenance tracking, passages, and expenses

PRAGMA foreign_keys = ON;

-- ============================================================================
-- SHIP'S LOG TABLES
-- ============================================================================

-- Automatic hourly log entries
CREATE TABLE IF NOT EXISTS log_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    entry_type TEXT NOT NULL DEFAULT 'auto',  -- 'auto', 'manual', 'port', 'event'

    -- Position
    latitude REAL,
    longitude REAL,

    -- Navigation
    course_over_ground REAL,  -- degrees
    speed_over_water REAL,    -- knots
    speed_over_ground REAL,   -- knots
    heading_true REAL,        -- degrees
    heading_magnetic REAL,    -- degrees

    -- Weather
    wind_speed_apparent REAL,     -- knots
    wind_direction_apparent REAL, -- degrees
    wind_speed_true REAL,         -- knots
    wind_direction_true REAL,     -- degrees
    barometric_pressure REAL,     -- hPa/mbar
    air_temperature REAL,         -- Celsius
    water_temperature REAL,       -- Celsius
    sea_state TEXT,               -- calm, slight, moderate, rough, very_rough
    visibility TEXT,              -- good, moderate, poor, fog
    weather_description TEXT,

    -- Vessel state
    depth REAL,                   -- meters
    engine_hours REAL,
    engine_rpm INTEGER,
    fuel_level REAL,              -- percentage or liters
    water_level REAL,             -- percentage or liters
    battery_voltage REAL,

    -- Watch and crew
    watch_captain TEXT,
    crew_on_watch TEXT,           -- JSON array of crew names

    -- Notes
    notes TEXT,

    -- Passage reference (optional)
    passage_id INTEGER REFERENCES passages(id) ON DELETE SET NULL,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_log_entries_timestamp ON log_entries(timestamp);
CREATE INDEX idx_log_entries_passage ON log_entries(passage_id);
CREATE INDEX idx_log_entries_type ON log_entries(entry_type);

-- Manual observations and notes
CREATE TABLE IF NOT EXISTS log_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    log_entry_id INTEGER REFERENCES log_entries(id) ON DELETE CASCADE,
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    category TEXT NOT NULL,  -- 'wildlife', 'vessel', 'navigation', 'safety', 'weather', 'other'
    observation TEXT NOT NULL,
    recorded_by TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Photo attachments for log entries
CREATE TABLE IF NOT EXISTS log_photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    log_entry_id INTEGER REFERENCES log_entries(id) ON DELETE CASCADE,
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    file_path TEXT NOT NULL,
    thumbnail_path TEXT,
    latitude REAL,
    longitude REAL,
    caption TEXT,
    recorded_by TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Port entries and clearances
CREATE TABLE IF NOT EXISTS port_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    log_entry_id INTEGER REFERENCES log_entries(id) ON DELETE SET NULL,
    port_name TEXT NOT NULL,
    country TEXT,
    port_code TEXT,          -- UNLOCODE or similar

    -- Entry/exit
    entry_type TEXT NOT NULL, -- 'arrival', 'departure'
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- Position
    latitude REAL,
    longitude REAL,
    berth_location TEXT,

    -- Clearance details
    customs_cleared BOOLEAN DEFAULT FALSE,
    immigration_cleared BOOLEAN DEFAULT FALSE,
    health_cleared BOOLEAN DEFAULT FALSE,
    port_authority_cleared BOOLEAN DEFAULT FALSE,
    clearance_number TEXT,
    clearance_date DATETIME,

    -- Documents
    documents_required TEXT,  -- JSON array
    documents_submitted TEXT, -- JSON array

    -- Fees and notes
    port_fees REAL,
    currency TEXT DEFAULT 'USD',
    notes TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_port_entries_timestamp ON port_entries(timestamp);
CREATE INDEX idx_port_entries_port ON port_entries(port_name);

-- Fuel and water consumption tracking
CREATE TABLE IF NOT EXISTS consumption_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resource_type TEXT NOT NULL,  -- 'fuel', 'water', 'lpg', 'diesel'

    -- Transaction
    transaction_type TEXT NOT NULL,  -- 'fill', 'consumption', 'transfer'
    quantity REAL NOT NULL,          -- liters or gallons
    unit TEXT DEFAULT 'liters',

    -- Tank info
    tank_name TEXT,
    level_before REAL,
    level_after REAL,

    -- Cost (for fills)
    cost REAL,
    currency TEXT DEFAULT 'USD',
    location TEXT,

    -- Reference
    log_entry_id INTEGER REFERENCES log_entries(id) ON DELETE SET NULL,
    passage_id INTEGER REFERENCES passages(id) ON DELETE SET NULL,

    notes TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_consumption_timestamp ON consumption_records(timestamp);
CREATE INDEX idx_consumption_type ON consumption_records(resource_type);


-- ============================================================================
-- MAINTENANCE TABLES
-- ============================================================================

-- Equipment database
CREATE TABLE IF NOT EXISTS equipment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,  -- 'engine', 'rigging', 'electronics', 'safety', 'plumbing', 'electrical', 'hull', 'sails', 'other'
    subcategory TEXT,

    -- Details
    manufacturer TEXT,
    model TEXT,
    serial_number TEXT,
    part_number TEXT,

    -- Installation
    install_date DATE,
    install_hours REAL,      -- engine hours at install
    purchase_date DATE,
    purchase_price REAL,
    currency TEXT DEFAULT 'USD',
    warranty_expires DATE,

    -- Location
    location TEXT,           -- where on boat

    -- Documentation
    manual_url TEXT,
    manual_file_path TEXT,
    notes TEXT,

    -- Status
    status TEXT DEFAULT 'active',  -- 'active', 'replaced', 'removed', 'failed'
    replaced_by_id INTEGER REFERENCES equipment(id),

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_equipment_category ON equipment(category);
CREATE INDEX idx_equipment_status ON equipment(status);

-- Service intervals and schedules
CREATE TABLE IF NOT EXISTS service_intervals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id INTEGER REFERENCES equipment(id) ON DELETE CASCADE,

    task_name TEXT NOT NULL,
    description TEXT,

    -- Interval types (one or more can be set)
    interval_hours REAL,     -- engine hours between service
    interval_days INTEGER,   -- calendar days between service
    interval_miles REAL,     -- nautical miles between service

    -- Priority
    priority TEXT DEFAULT 'normal',  -- 'critical', 'high', 'normal', 'low'

    -- Last service
    last_service_date DATETIME,
    last_service_hours REAL,
    last_service_miles REAL,

    -- Tracking
    is_active BOOLEAN DEFAULT TRUE,

    -- Parts and supplies
    parts_required TEXT,     -- JSON array of part references
    estimated_time_minutes INTEGER,
    estimated_cost REAL,
    currency TEXT DEFAULT 'USD',

    -- How-to
    procedure TEXT,
    how_to_url TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_service_intervals_equipment ON service_intervals(equipment_id);
CREATE INDEX idx_service_intervals_active ON service_intervals(is_active);

-- Maintenance history
CREATE TABLE IF NOT EXISTS maintenance_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id INTEGER REFERENCES equipment(id) ON DELETE SET NULL,
    service_interval_id INTEGER REFERENCES service_intervals(id) ON DELETE SET NULL,

    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    task_name TEXT NOT NULL,
    description TEXT,

    -- Work details
    work_type TEXT NOT NULL,  -- 'scheduled', 'repair', 'inspection', 'upgrade', 'replacement'
    status TEXT DEFAULT 'completed',  -- 'completed', 'in_progress', 'deferred'

    -- Tracking
    engine_hours REAL,
    odometer_miles REAL,

    -- Time and cost
    time_spent_minutes INTEGER,
    labor_cost REAL,
    parts_cost REAL,
    total_cost REAL,
    currency TEXT DEFAULT 'USD',

    -- Parts used
    parts_used TEXT,         -- JSON array

    -- Performed by
    performed_by TEXT,
    location TEXT,           -- where work was done

    -- Documentation
    notes TEXT,
    photos TEXT,             -- JSON array of file paths
    receipts TEXT,           -- JSON array of file paths

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_maintenance_timestamp ON maintenance_records(timestamp);
CREATE INDEX idx_maintenance_equipment ON maintenance_records(equipment_id);
CREATE INDEX idx_maintenance_type ON maintenance_records(work_type);

-- Parts inventory
CREATE TABLE IF NOT EXISTS parts_inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    part_number TEXT,
    manufacturer TEXT,

    -- Category
    category TEXT,
    equipment_id INTEGER REFERENCES equipment(id) ON DELETE SET NULL,

    -- Quantity
    quantity INTEGER NOT NULL DEFAULT 0,
    minimum_quantity INTEGER DEFAULT 1,
    unit TEXT DEFAULT 'piece',

    -- Storage
    storage_location TEXT,
    bin_number TEXT,

    -- Cost
    unit_cost REAL,
    currency TEXT DEFAULT 'USD',

    -- Supplier
    supplier TEXT,
    supplier_part_number TEXT,
    reorder_url TEXT,

    -- Notes
    notes TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_parts_category ON parts_inventory(category);
CREATE INDEX idx_parts_equipment ON parts_inventory(equipment_id);
CREATE INDEX idx_parts_location ON parts_inventory(storage_location);

-- How-to guides and manuals library
CREATE TABLE IF NOT EXISTS documentation (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    doc_type TEXT NOT NULL,  -- 'manual', 'howto', 'video', 'article', 'checklist'

    -- Categorization
    category TEXT,
    equipment_id INTEGER REFERENCES equipment(id) ON DELETE SET NULL,
    tags TEXT,               -- JSON array

    -- Content
    content TEXT,            -- for inline content
    file_path TEXT,          -- for PDF/files
    url TEXT,                -- for online resources

    -- Metadata
    author TEXT,
    source TEXT,
    created_date DATE,

    notes TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_documentation_type ON documentation(doc_type);
CREATE INDEX idx_documentation_equipment ON documentation(equipment_id);


-- ============================================================================
-- PASSAGE RECORDS
-- ============================================================================

CREATE TABLE IF NOT EXISTS passages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,

    -- Start point
    start_port TEXT NOT NULL,
    start_country TEXT,
    start_latitude REAL,
    start_longitude REAL,
    departure_time DATETIME NOT NULL,

    -- End point
    end_port TEXT,
    end_country TEXT,
    end_latitude REAL,
    end_longitude REAL,
    arrival_time DATETIME,

    -- Status
    status TEXT DEFAULT 'in_progress',  -- 'planned', 'in_progress', 'completed', 'aborted'

    -- Distance and performance
    distance_planned REAL,    -- nautical miles
    distance_actual REAL,
    duration_hours REAL,
    average_speed REAL,       -- knots
    max_speed REAL,

    -- Consumption
    fuel_used REAL,           -- liters
    water_used REAL,          -- liters
    fuel_efficiency REAL,     -- nm per liter or liters per hour

    -- Weather summary
    weather_summary TEXT,
    predominant_wind_direction TEXT,
    average_wind_speed REAL,
    max_wind_speed REAL,
    sea_state_summary TEXT,

    -- Crew
    captain TEXT,
    crew TEXT,                -- JSON array of crew members

    -- Notable events
    notable_events TEXT,
    challenges TEXT,
    highlights TEXT,

    -- Notes
    notes TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_passages_status ON passages(status);
CREATE INDEX idx_passages_departure ON passages(departure_time);

-- Waypoints for passages
CREATE TABLE IF NOT EXISTS passage_waypoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    passage_id INTEGER NOT NULL REFERENCES passages(id) ON DELETE CASCADE,
    sequence_number INTEGER NOT NULL,

    name TEXT,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,

    -- Planned vs actual
    planned_arrival DATETIME,
    actual_arrival DATETIME,

    notes TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_waypoints_passage ON passage_waypoints(passage_id);


-- ============================================================================
-- EXPENSES TABLES
-- ============================================================================

CREATE TABLE IF NOT EXISTS expense_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    parent_id INTEGER REFERENCES expense_categories(id) ON DELETE SET NULL,
    icon TEXT,
    color TEXT,
    budget_monthly REAL,
    budget_currency TEXT DEFAULT 'USD',

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Default categories
INSERT OR IGNORE INTO expense_categories (name, icon) VALUES
    ('Fuel', 'fuel'),
    ('Marina', 'anchor'),
    ('Provisions', 'shopping-cart'),
    ('Repairs', 'tool'),
    ('Parts', 'cog'),
    ('Insurance', 'shield'),
    ('Registration', 'file-text'),
    ('Communication', 'wifi'),
    ('Entertainment', 'music'),
    ('Dining', 'utensils'),
    ('Transportation', 'car'),
    ('Medical', 'heart'),
    ('Visas', 'passport'),
    ('Other', 'dots');

CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    date DATE NOT NULL,

    -- Category
    category_id INTEGER REFERENCES expense_categories(id) ON DELETE SET NULL,
    category_name TEXT,      -- denormalized for convenience
    subcategory TEXT,

    -- Amount
    amount REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD',
    amount_usd REAL,         -- converted amount for reporting
    exchange_rate REAL,

    -- Details
    description TEXT NOT NULL,
    vendor TEXT,
    location TEXT,
    country TEXT,

    -- Payment
    payment_method TEXT,     -- 'cash', 'card', 'transfer', 'crypto'

    -- References
    passage_id INTEGER REFERENCES passages(id) ON DELETE SET NULL,
    maintenance_id INTEGER REFERENCES maintenance_records(id) ON DELETE SET NULL,

    -- Documentation
    receipt_path TEXT,
    notes TEXT,

    -- Flags
    is_business BOOLEAN DEFAULT FALSE,
    is_reimbursable BOOLEAN DEFAULT FALSE,
    is_reimbursed BOOLEAN DEFAULT FALSE,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_expenses_date ON expenses(date);
CREATE INDEX idx_expenses_category ON expenses(category_id);
CREATE INDEX idx_expenses_passage ON expenses(passage_id);

-- Currency exchange rates cache
CREATE TABLE IF NOT EXISTS exchange_rates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    base_currency TEXT NOT NULL,
    target_currency TEXT NOT NULL,
    rate REAL NOT NULL,
    date DATE NOT NULL,
    source TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(base_currency, target_currency, date)
);

CREATE INDEX idx_exchange_rates_date ON exchange_rates(date);
CREATE INDEX idx_exchange_rates_currencies ON exchange_rates(base_currency, target_currency);

-- Budget tracking
CREATE TABLE IF NOT EXISTS budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    period_type TEXT NOT NULL,  -- 'monthly', 'yearly', 'passage', 'custom'
    start_date DATE NOT NULL,
    end_date DATE,

    total_budget REAL NOT NULL,
    currency TEXT DEFAULT 'USD',

    -- Category budgets (JSON object mapping category_id to amount)
    category_budgets TEXT,

    notes TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- ============================================================================
-- CREW TABLE
-- ============================================================================

CREATE TABLE IF NOT EXISTS crew_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    role TEXT,               -- 'captain', 'crew', 'guest'

    -- Contact
    email TEXT,
    phone TEXT,
    emergency_contact TEXT,
    emergency_phone TEXT,

    -- Certification
    certifications TEXT,     -- JSON array

    -- Documents
    passport_number TEXT,
    passport_expiry DATE,
    nationality TEXT,

    -- Status
    is_active BOOLEAN DEFAULT TRUE,

    notes TEXT,

    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- ============================================================================
-- VIEWS FOR REPORTING
-- ============================================================================

-- Daily summary view
CREATE VIEW IF NOT EXISTS v_daily_summary AS
SELECT
    DATE(timestamp) as date,
    COUNT(*) as entry_count,
    AVG(speed_over_ground) as avg_speed,
    MAX(speed_over_ground) as max_speed,
    AVG(wind_speed_true) as avg_wind,
    MAX(wind_speed_true) as max_wind,
    SUM(CASE WHEN entry_type = 'manual' THEN 1 ELSE 0 END) as manual_entries
FROM log_entries
GROUP BY DATE(timestamp);

-- Upcoming maintenance view
CREATE VIEW IF NOT EXISTS v_upcoming_maintenance AS
SELECT
    si.id,
    si.task_name,
    e.name as equipment_name,
    e.category,
    si.priority,
    si.last_service_date,
    si.interval_days,
    CASE
        WHEN si.interval_days IS NOT NULL THEN
            DATE(si.last_service_date, '+' || si.interval_days || ' days')
        ELSE NULL
    END as next_due_date,
    CASE
        WHEN si.interval_days IS NOT NULL THEN
            JULIANDAY(DATE(si.last_service_date, '+' || si.interval_days || ' days')) - JULIANDAY('now')
        ELSE NULL
    END as days_until_due
FROM service_intervals si
JOIN equipment e ON si.equipment_id = e.id
WHERE si.is_active = 1 AND e.status = 'active'
ORDER BY days_until_due ASC;

-- Monthly expenses view
CREATE VIEW IF NOT EXISTS v_monthly_expenses AS
SELECT
    strftime('%Y-%m', date) as month,
    category_name,
    currency,
    SUM(amount) as total_amount,
    SUM(amount_usd) as total_usd,
    COUNT(*) as transaction_count
FROM expenses
GROUP BY strftime('%Y-%m', date), category_name, currency;

-- Passage statistics view
CREATE VIEW IF NOT EXISTS v_passage_stats AS
SELECT
    id,
    name,
    start_port,
    end_port,
    status,
    distance_actual,
    duration_hours,
    average_speed,
    fuel_used,
    CASE
        WHEN distance_actual > 0 AND fuel_used > 0 THEN
            distance_actual / fuel_used
        ELSE NULL
    END as nm_per_liter,
    CASE
        WHEN duration_hours > 0 AND fuel_used > 0 THEN
            fuel_used / duration_hours
        ELSE NULL
    END as liters_per_hour
FROM passages;
