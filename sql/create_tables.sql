-- Production data by lease and month
CREATE TABLE IF NOT EXISTS production (
    id INTEGER PRIMARY KEY,
    lease_no INTEGER,
    cycle_year INTEGER,
    cycle_month INTEGER,
    cycle_date DATE,
    county_name VARCHAR,
    operator_no INTEGER,
    operator_name VARCHAR,
    field_no INTEGER,
    field_name VARCHAR,
    lease_name VARCHAR,
    district_no INTEGER,
    oil_prod_vol DECIMAL,
    gas_prod_vol DECIMAL,
    cond_prod_vol DECIMAL,
    csgd_prod_vol DECIMAL
);

-- Well completion data
CREATE TABLE IF NOT EXISTS wells (
    id INTEGER PRIMARY KEY,
    api_county_code INTEGER,
    api_unique_no INTEGER,
    api_number VARCHAR,
    lease_no INTEGER,
    well_no VARCHAR,
    county_name VARCHAR,
    district_name VARCHAR,
    oil_gas_code VARCHAR,
    wellbore_shutin_dt INTEGER,
    well_shutin_dt INTEGER
);

-- Create indexes for fast queries
CREATE INDEX IF NOT EXISTS idx_prod_county ON production(county_name);
CREATE INDEX IF NOT EXISTS idx_prod_lease ON production(lease_no);
CREATE INDEX IF NOT EXISTS idx_prod_date ON production(cycle_date);
CREATE INDEX IF NOT EXISTS idx_wells_api ON wells(api_number);
CREATE INDEX IF NOT EXISTS idx_wells_lease ON wells(lease_no);