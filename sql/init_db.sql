-- Phase 5 PostgreSQL schema for live steel supply chain digital twin

CREATE TABLE IF NOT EXISTS dim_plants (
    uid TEXT PRIMARY KEY,
    city TEXT,
    state TEXT,
    country TEXT,
    iso3 TEXT,
    region TEXT,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    plant_type TEXT,
    process_family TEXT,
    supply_chain_tier TEXT,
    capacity_mtpa DOUBLE PRECISION,
    hourly_margin_cr DOUBLE PRECISION,
    is_focal_network BOOLEAN,
    pagerank_score DOUBLE PRECISION,
    betweenness_score DOUBLE PRECISION,
    key_raw_materials TEXT
);

CREATE TABLE IF NOT EXISTS fact_live_risk (
    id SERIAL PRIMARY KEY,
    event_ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sim_day INTEGER NOT NULL,
    uid TEXT NOT NULL REFERENCES dim_plants(uid),
    src_uid TEXT,
    commodity TEXT,
    is_monsoon BOOLEAN,
    delay_days DOUBLE PRECISION,
    moisture_pct DOUBLE PRECISION,
    buffer_days_remaining DOUBLE PRECISION,
    pred_disruption_prob_72h DOUBLE PRECISION,
    pred_fuel_penalty_kg_t DOUBLE PRECISION,
    margin_at_risk_cr DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS fact_buffer_roi (
    id SERIAL PRIMARY KEY,
    event_ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sim_day INTEGER NOT NULL,
    uid TEXT NOT NULL REFERENCES dim_plants(uid),
    baseline_prob_72h DOUBLE PRECISION,
    buffered_prob_72h DOUBLE PRECISION,
    buffer_added_days DOUBLE PRECISION,
    protected_margin_cr DOUBLE PRECISION,
    holding_cost_cr DOUBLE PRECISION,
    net_roi_cr DOUBLE PRECISION
);

CREATE INDEX IF NOT EXISTS idx_fact_live_risk_uid_ts ON fact_live_risk (uid, event_ts DESC);
CREATE INDEX IF NOT EXISTS idx_fact_buffer_roi_uid_ts ON fact_buffer_roi (uid, event_ts DESC);
