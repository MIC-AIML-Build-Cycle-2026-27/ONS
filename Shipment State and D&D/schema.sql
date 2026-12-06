-- Active shipment state (1 row per container)
CREATE TABLE shipments (
    container_id VARCHAR(20) PRIMARY KEY,
    carrier_scac VARCHAR(10) NOT NULL,
    port_of_discharge VARCHAR(10) NOT NULL, 
    current_milestone VARCHAR(32) NOT NULL,
    milestones JSONB NOT NULL DEFAULT '{}'::jsonb,
    dd_risk_level VARCHAR(16) NOT NULL DEFAULT 'LOW',
    accrued_dd_usd NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Carrier tariff rules & per-port buffer config
CREATE TABLE dd_tariff_rules (
    id SERIAL PRIMARY KEY,
    carrier_scac VARCHAR(10) NOT NULL,
    port_unlocode VARCHAR(10) NOT NULL,
    fee_type VARCHAR(16) NOT NULL, 
    carrier_free_days INT NOT NULL,
    port_buffer_days INT NOT NULL DEFAULT 0,
    exclude_weekends BOOLEAN NOT NULL DEFAULT TRUE,
    exclude_holidays BOOLEAN NOT NULL DEFAULT TRUE,
    port_timezone VARCHAR(64) NOT NULL DEFAULT 'UTC',
    daily_rate_tiers JSONB NOT NULL,
    UNIQUE (carrier_scac, port_unlocode, fee_type)
);

-- Port-specific public holiday calendar
CREATE TABLE port_holidays (
    port_unlocode VARCHAR(10) NOT NULL,
    holiday_date DATE NOT NULL,
    holiday_name VARCHAR(128) NOT NULL,
    PRIMARY KEY (port_unlocode, holiday_date)
);

-- Immutable Audit Trail (Append-only)
CREATE TABLE shipment_audit_log (
    audit_id BIGSERIAL PRIMARY KEY,
    event_id VARCHAR(64) UNIQUE NOT NULL, 
    container_id VARCHAR(20) NOT NULL,
    event_type VARCHAR(32) NOT NULL,      
    previous_milestone VARCHAR(32),
    new_milestone VARCHAR(32),
    event_timestamp TIMESTAMPTZ NOT NULL,
    dd_snapshot JSONB NOT NULL,           
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Seed Data
INSERT INTO port_holidays (port_unlocode, holiday_date, holiday_name) VALUES
    ('USLAX', '2026-07-03', 'Independence Day (Observed)'),
    ('USLAX', '2026-09-07', 'Labor Day');