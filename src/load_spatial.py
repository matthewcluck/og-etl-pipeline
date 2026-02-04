"""
Load spatial data (sections) into DuckDB.
"""
import duckdb
import geopandas as gpd
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_sections_to_duckdb(db_path="data/rrc.duckdb"):
    """Load section polygons into DuckDB."""
    
    conn = duckdb.connect(db_path)
    
    # Install and load spatial extension
    conn.execute("INSTALL spatial;")
    conn.execute("LOAD spatial;")
    
    logger.info("Loading section polygons...")
    
    # Read shapefile with geopandas
    sections = gpd.read_file("data/raw/surv329p.shp")
    
    # Make sure it's in WGS84 (EPSG:4326) for web mapping
    if sections.crs != "EPSG:4326":
        logger.info(f"  Reprojecting from {sections.crs} to EPSG:4326")
        sections = sections.to_crs("EPSG:4326")
    
    logger.info(f"  Loaded {len(sections):,} sections")
    logger.info(f"  Columns: {list(sections.columns)}")
    
    # Convert geometry to WKT (Well-Known Text) for DuckDB
    sections['geometry_wkt'] = sections['geometry'].apply(lambda geom: geom.wkt)
    
    # Drop the original geometry column
    sections_df = sections.drop(columns=['geometry'])
    
    # Show sample
    print("\nSection data sample:")
    print(sections_df[['ABSTRACT_N', 'LEVEL1_SUR', 'LEVEL2_BLO']].head())
    
    # Register with DuckDB
    conn.register('sections_temp', sections_df)
    
    # Create table with spatial geometry
    conn.execute("""
        CREATE OR REPLACE TABLE sections AS
        SELECT 
            ABSTRACT_N as abstract_id,
            LEVEL1_SUR as survey_name,
            LEVEL2_BLO as block_info,
            LEVEL3_SUR as level3_survey,
            LEVEL4_SUR as level4_survey,
            ABSTRACT_L as abstract_label,
            SHAPE_AREA as area,
            SHAPE_LEN as perimeter,
            ST_GeomFromText(geometry_wkt) as geometry,
            geometry_wkt
        FROM sections_temp
    """)
    
    # Create spatial index
    logger.info("  Creating spatial index...")
    
    # Get count
    count = conn.execute("SELECT COUNT(*) FROM sections").fetchone()[0]
    logger.info(f"✓ Loaded {count:,} sections into database")
    
    # Calculate centroids for easier mapping
    logger.info("  Calculating section centroids...")
    conn.execute("""
        CREATE OR REPLACE TABLE section_centroids AS
        SELECT 
            abstract_id,
            survey_name,
            block_info,
            ST_X(ST_Centroid(geometry)) as longitude,
            ST_Y(ST_Centroid(geometry)) as latitude
        FROM sections
    """)
    
    centroid_count = conn.execute("SELECT COUNT(*) FROM section_centroids").fetchone()[0]
    logger.info(f"✓ Created {centroid_count:,} section centroids")
    
    conn.close()


if __name__ == "__main__":
    load_sections_to_duckdb()