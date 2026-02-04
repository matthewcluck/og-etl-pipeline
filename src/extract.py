"""
Data extraction module using DuckDB for efficient large file processing.
"""
import duckdb
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RRCExtractor:
    """Extract data from Texas RRC files using DuckDB."""
    
    def __init__(self, data_dir="data/raw", db_path="data/rrc.duckdb"):
        self.data_dir = Path(data_dir)
        self.db_path = db_path
        self.conn = duckdb.connect(db_path)
    
    def extract_production_data(self, county_name="MIDLAND"):
        """
        Extract production data using DuckDB's efficient CSV reader.
        
        DuckDB reads and filters in one pass - much faster than pandas.
        """
        file_path = self.data_dir / "OG_COUNTY_LEASE_CYCLE_DATA_TABLE.dsv"
        
        logger.info(f"Extracting production data from {file_path.name}")
        logger.info(f"Filtering for county: {county_name}")
        
        # DuckDB reads and filters directly from disk
        # Note: }} escapes the } character in f-string
        query = f"""
        CREATE OR REPLACE TABLE production_raw AS
        SELECT *
        FROM read_csv(
            '{file_path}',
            delim='}}',
            header=true,
            ignore_errors=true
        )
        WHERE COUNTY_NAME = '{county_name}';
        """
        
        self.conn.execute(query)
        
        # Get row count
        result = self.conn.execute("SELECT COUNT(*) FROM production_raw").fetchone()
        row_count = result[0]
        
        logger.info(f"✓ Loaded {row_count:,} {county_name} production records")
        
        # Show date range
        date_range = self.conn.execute("""
            SELECT MIN(CYCLE_YEAR), MAX(CYCLE_YEAR) 
            FROM production_raw
        """).fetchone()
        
        logger.info(f"  Date range: {date_range[0]} - {date_range[1]}")
        
        return row_count
    
    def extract_well_data(self, county_name="MIDLAND"):
        """
        Extract well completion data using DuckDB.
        """
        file_path = self.data_dir / "OG_WELL_COMPLETION_DATA_TABLE.dsv"
        
        logger.info(f"Extracting well data from {file_path.name}")
        
        query = f"""
        CREATE OR REPLACE TABLE wells_raw AS
        SELECT *
        FROM read_csv(
            '{file_path}',
            delim='}}',
            header=true,
            ignore_errors=true
        )
        WHERE COUNTY_NAME = '{county_name}';
        """
        
        self.conn.execute(query)
        
        # Get row count
        result = self.conn.execute("SELECT COUNT(*) FROM wells_raw").fetchone()
        row_count = result[0]
        
        logger.info(f"✓ Loaded {row_count:,} {county_name} wells")
        
        return row_count
    
    def preview_data(self, table_name, limit=5):
        """Preview data from a table."""
        return self.conn.execute(f"SELECT * FROM {table_name} LIMIT {limit}").df()
    
    def close(self):
        """Close database connection."""
        self.conn.close()


if __name__ == "__main__":
    # Test the extractor
    extractor = RRCExtractor()
    
    # Extract data (DuckDB handles it all)
    extractor.extract_production_data(county_name="MIDLAND")
    extractor.extract_well_data(county_name="MIDLAND")
    
    # Preview
    print("\nProduction Data Sample:")
    print(extractor.preview_data("production_raw"))
    
    print("\nWell Data Sample:")
    print(extractor.preview_data("wells_raw"))
    
    extractor.close()