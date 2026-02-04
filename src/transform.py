"""
Data transformation module - cleans and enriches RRC data.
"""
import duckdb
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RRCTransformer:
    """Transform and clean RRC data using SQL."""
    
    def __init__(self, db_path="data/rrc.duckdb"):
        self.conn = duckdb.connect(db_path)
    
    def transform_production_data(self):
        """
        Clean and transform production data.
        
        Transformations:
        - Parse dates from CYCLE_YEAR/CYCLE_MONTH
        - Clean numeric fields (handle nulls)
        - Filter out records with zero production
        - Create derived metrics
        """
        logger.info("Transforming production data...")
        
        query = """
                CREATE OR REPLACE TABLE production_clean AS
                SELECT
                    -- IDs
                    ROW_NUMBER() OVER () AS id,
                    CAST(LEASE_NO AS INTEGER) as lease_no,
                    CAST(CYCLE_YEAR AS INTEGER) as cycle_year,
                    CAST(CYCLE_MONTH AS INTEGER) as cycle_month,
                    
                    -- Create proper date
                    MAKE_DATE(
                        CAST(CYCLE_YEAR AS INTEGER), 
                        CAST(CYCLE_MONTH AS INTEGER), 
                        1
                    ) as cycle_date,
                    
                    -- Identifiers
                    COUNTY_NAME as county_name,
                    CAST(OPERATOR_NO AS INTEGER) as operator_no,
                    OPERATOR_NAME as operator_name,
                    CAST(FIELD_NO AS INTEGER) as field_no,
                    FIELD_NAME as field_name,
                    LEASE_NAME as lease_name,
                    CAST(DISTRICT_NO AS INTEGER) as district_no,
                    
                -- Production volumes (safe conversion, treat empty/null as 0)
                            COALESCE(TRY_CAST(CNTY_LSE_OIL_PROD_VOL AS DECIMAL), 0) as oil_prod_vol,
                            COALESCE(TRY_CAST(CNTY_LSE_GAS_PROD_VOL AS DECIMAL), 0) as gas_prod_vol,
                            COALESCE(TRY_CAST(CNTY_LSE_COND_PROD_VOL AS DECIMAL), 0) as cond_prod_vol,
                            COALESCE(TRY_CAST(CNTY_LSE_CSGD_PROD_VOL AS DECIMAL), 0) as csgd_prod_vol,
                            
                            -- Total production (BOE - barrels of oil equivalent)
                            -- 1 BBL oil = 1 BOE, 6 MCF gas = 1 BOE
                            COALESCE(TRY_CAST(CNTY_LSE_OIL_PROD_VOL AS DECIMAL), 0) + 
                            (COALESCE(TRY_CAST(CNTY_LSE_GAS_PROD_VOL AS DECIMAL), 0) / 6.0) as total_boe
                    
                FROM production_raw
                WHERE 
                    -- Only keep records with actual production
                    (TRY_CAST(CNTY_LSE_OIL_PROD_VOL AS DECIMAL) > 0 
                    OR TRY_CAST(CNTY_LSE_GAS_PROD_VOL AS DECIMAL) > 0)
                    -- Valid dates
                    AND TRY_CAST(CYCLE_YEAR AS INTEGER) >= 1993
                    AND TRY_CAST(CYCLE_YEAR AS INTEGER) <= 2026
                    AND TRY_CAST(CYCLE_MONTH AS INTEGER) >= 1
                    AND TRY_CAST(CYCLE_MONTH AS INTEGER) <= 12
                ORDER BY cycle_date DESC, lease_no;
                """
        
        self.conn.execute(query)
        
        # Get stats
        stats = self.conn.execute("""
            SELECT 
                COUNT(*) as total_records,
                COUNT(DISTINCT lease_no) as unique_leases,
                MIN(cycle_date) as earliest_date,
                MAX(cycle_date) as latest_date,
                SUM(oil_prod_vol) as total_oil,
                SUM(gas_prod_vol) as total_gas
            FROM production_clean
        """).fetchone()
        
        logger.info(f"✓ Production data transformed")
        logger.info(f"  Records: {stats[0]:,}")
        logger.info(f"  Unique leases: {stats[1]:,}")
        logger.info(f"  Date range: {stats[2]} to {stats[3]}")
        logger.info(f"  Total oil: {stats[4]:,.0f} BBL")
        logger.info(f"  Total gas: {stats[5]:,.0f} MCF")
        
        return stats
    
    def transform_well_data(self):
        """
        Clean and transform well completion data.
        """
        logger.info("Transforming well data...")
        
        query = """
                CREATE OR REPLACE TABLE wells_clean AS
                SELECT
                    ROW_NUMBER() OVER () AS id,
                    CAST(API_COUNTY_CODE AS INTEGER) as api_county_code,
                    CAST(API_UNIQUE_NO AS INTEGER) as api_unique_no,
                    
                    -- Create full API number (42 = Texas state code)
                    '42' || LPAD(CAST(API_COUNTY_CODE AS VARCHAR), 3, '0') || 
                    LPAD(CAST(API_UNIQUE_NO AS VARCHAR), 5, '0') as api_number,
                    
                    CAST(LEASE_NO AS INTEGER) as lease_no,
                    WELL_NO as well_no,
                    COUNTY_NAME as county_name,
                    DISTRICT_NAME as district_name,
                    OIL_GAS_CODE as oil_gas_code,
                    
                    -- Dates (cast to integer first)
                    COALESCE(TRY_CAST(WELLBORE_SHUTIN_DT AS INTEGER), 0) as wellbore_shutin_dt,
                    COALESCE(TRY_CAST(WELL_SHUTIN_DT AS INTEGER), 0) as well_shutin_dt,
                    
                    -- Status
                    CASE 
                        WHEN COALESCE(TRY_CAST(WELL_SHUTIN_DT AS INTEGER), 0) > 0 THEN 'Shut-in'
                        ELSE 'Active'
                    END as well_status
                    
                FROM wells_raw
                WHERE API_UNIQUE_NO IS NOT NULL;
                """
        
        self.conn.execute(query)
        
        # Get stats
        stats = self.conn.execute("""
            SELECT 
                COUNT(*) as total_wells,
                COUNT(DISTINCT lease_no) as unique_leases,
                SUM(CASE WHEN well_status = 'Active' THEN 1 ELSE 0 END) as active_wells,
                SUM(CASE WHEN well_status = 'Shut-in' THEN 1 ELSE 0 END) as shutin_wells
            FROM wells_clean
        """).fetchone()
        
        logger.info(f"✓ Well data transformed")
        logger.info(f"  Total wells: {stats[0]:,}")
        logger.info(f"  Unique leases: {stats[1]:,}")
        logger.info(f"  Active: {stats[2]:,}")
        logger.info(f"  Shut-in: {stats[3]:,}")
        
        return stats
    
    def create_summary_metrics(self):
        """
        Create aggregated metrics by lease.
        """
        logger.info("Creating summary metrics...")
        
        query = """
        CREATE OR REPLACE TABLE lease_summary AS
        SELECT
            lease_no,
            lease_name,
            operator_name,
            field_name,
            
            -- Date range
            MIN(cycle_date) as first_production_date,
            MAX(cycle_date) as last_production_date,
            
            -- Total production
            SUM(oil_prod_vol) as total_oil_bbls,
            SUM(gas_prod_vol) as total_gas_mcf,
            SUM(total_boe) as total_boe,
            
            -- Average monthly production
            AVG(oil_prod_vol) as avg_monthly_oil,
            AVG(gas_prod_vol) as avg_monthly_gas,
            
            -- Recent production (last 12 months)
            SUM(CASE WHEN cycle_date >= CURRENT_DATE - INTERVAL '12 months' 
                THEN oil_prod_vol ELSE 0 END) as oil_last_12mo,
            SUM(CASE WHEN cycle_date >= CURRENT_DATE - INTERVAL '12 months' 
                THEN gas_prod_vol ELSE 0 END) as gas_last_12mo,
            
            -- Production months
            COUNT(*) as months_producing
            
        FROM production_clean
        GROUP BY lease_no, lease_name, operator_name, field_name
        ORDER BY total_boe DESC;
        """
        
        self.conn.execute(query)
        
        count = self.conn.execute("SELECT COUNT(*) FROM lease_summary").fetchone()[0]
        logger.info(f"✓ Created summary for {count:,} leases")
        
        return count
    
    def preview_transformed_data(self, table_name="production_clean", limit=5):
        """Preview transformed data."""
        return self.conn.execute(
            f"SELECT * FROM {table_name} LIMIT {limit}"
        ).df()
    
    def close(self):
        """Close database connection."""
        self.conn.close()


if __name__ == "__main__":
    # Test the transformer
    transformer = RRCTransformer()
    
    # Transform data
    transformer.transform_production_data()
    transformer.transform_well_data()
    transformer.create_summary_metrics()
    
    # Preview
    print("\n" + "="*60)
    print("PRODUCTION DATA (Cleaned):")
    print("="*60)
    print(transformer.preview_transformed_data("production_clean"))
    
    print("\n" + "="*60)
    print("WELL DATA (Cleaned):")
    print("="*60)
    print(transformer.preview_transformed_data("wells_clean"))
    
    print("\n" + "="*60)
    print("LEASE SUMMARY (Top Producers):")
    print("="*60)
    print(transformer.preview_transformed_data("lease_summary"))
    
    transformer.close()