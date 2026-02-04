"""
Load well location data and join to production.
"""
import duckdb
import geopandas as gpd
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_well_locations(db_path="data/rrc.duckdb"):
    """Load well surface locations into DuckDB."""
    
    conn = duckdb.connect(db_path)
    conn.execute("LOAD spatial;")
    
    logger.info("Loading well surface locations...")
    
    # Read surface locations shapefile
    wells = gpd.read_file("data/raw/well329s.shp")
    
    # Reproject to WGS84 if needed
    if wells.crs != "EPSG:4326":
        logger.info(f"  Reprojecting from {wells.crs} to EPSG:4326")
        wells = wells.to_crs("EPSG:4326")
    
    logger.info(f"  Loaded {len(wells):,} well locations")
    logger.info(f"  Columns: {list(wells.columns)}")
    
    # Show sample
    print("\nWell location data sample:")
    print(wells.head())
    
    # Extract coordinates
    wells['longitude'] = wells.geometry.x
    wells['latitude'] = wells.geometry.y
    
    # Drop geometry for DuckDB (we have lat/lon)
    wells_df = wells.drop(columns=['geometry'])
    
    # Register with DuckDB
    conn.register('well_locations_temp', wells_df)
    
    # Create permanent table
    conn.execute("""
        CREATE OR REPLACE TABLE well_locations AS
        SELECT * FROM well_locations_temp
    """)
    
    # Get stats
    count = conn.execute("SELECT COUNT(*) FROM well_locations").fetchone()[0]
    logger.info(f"✓ Loaded {count:,} well locations into database")
    
    # Check for API column
    api_cols = [col for col in wells_df.columns if 'API' in col.upper()]
    logger.info(f"  API-related columns: {api_cols}")
    
    conn.close()


if __name__ == "__main__":
    load_well_locations()