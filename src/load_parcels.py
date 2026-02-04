"""
Load BLM parcel data into DuckDB.
"""
import duckdb
import geopandas as gpd
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_parcels_to_duckdb(db_path="data/rrc.duckdb"):
    """Load BLM parcel polygons into DuckDB."""
    
    conn = duckdb.connect(db_path)
    conn.execute("LOAD spatial;")
    
    logger.info("Loading BLM parcels...")
    
    # Read shapefile with geopandas
    parcels = gpd.read_file("data/raw/BM_Parcel.shp")
    
    # Filter out null geometries
    parcels = parcels[parcels.geometry.notnull()]
    logger.info(f"  Filtered to {len(parcels):,} parcels with valid geometry")
    
    # Reproject to WGS84 if needed
    if parcels.crs != "EPSG:4326":
        logger.info(f"  Reprojecting from {parcels.crs} to EPSG:4326")
        parcels = parcels.to_crs("EPSG:4326")
    
    logger.info(f"  Columns: {list(parcels.columns)}")
    
    # Show sample
    print("\nParcel data sample:")
    print(parcels[['PIN', 'ADDRESS', 'Acres', 'LANDUSE']].head())
    
    # Convert geometry to WKT
    parcels['geometry_wkt'] = parcels['geometry'].apply(lambda geom: geom.wkt)
    
    # Drop the original geometry column
    parcels_df = parcels.drop(columns=['geometry'])
    
    # Register with DuckDB
    conn.register('parcels_temp', parcels_df)
    
    # Create table with spatial geometry and attributes
    conn.execute("""
        CREATE OR REPLACE TABLE parcels AS
        SELECT 
            PIN as parcel_id,
            ADDRESS as address,
            Acres as acres,
            LANDUSE as land_use,
            ST_GeomFromText(geometry_wkt) as geometry,
            geometry_wkt
        FROM parcels_temp
    """)
    
    # Get count
    count = conn.execute("SELECT COUNT(*) FROM parcels").fetchone()[0]
    logger.info(f"✓ Loaded {count:,} parcels into database")
    
    # Calculate total acreage
    total_acres = conn.execute("SELECT SUM(acres) FROM parcels").fetchone()[0]
    logger.info(f"  Total acreage: {total_acres:,.0f}")
    
    conn.close()


    if __name__ == "__main__":
        load_parcels_to_duckdb()