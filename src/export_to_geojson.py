"""
Export DuckDB data to GeoJSON for static HTML demo.
"""
import duckdb
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def export_to_geojson(db_path="data/rrc.duckdb"):
    """Export layers to GeoJSON."""
    
    conn = duckdb.connect(db_path, read_only=True)
    conn.execute("LOAD spatial;")
    
    # Create output directory
    import os
    os.makedirs('data/geojson', exist_ok=True)
    
    # Export leases
    logger.info("Exporting leases...")
    leases = conn.execute("""
        SELECT 
            ST_AsGeoJSON(ST_Point(longitude, latitude)) as geometry,
            lease_name,
            operator_name,
            field_name,
            well_count,
            active_wells,
            CAST(total_oil_bbls AS INTEGER) as total_oil,
            CAST(total_gas_mcf AS INTEGER) as total_gas,
            CAST(total_boe AS INTEGER) as total_boe,
            months_producing
        FROM lease_locations
    """).fetchall()
    
    features = []
    for row in leases:
        features.append({
            'type': 'Feature',
            'geometry': json.loads(row[0]),
            'properties': {
                'lease_name': row[1],
                'operator': row[2],
                'field': row[3],
                'well_count': row[4],
                'active_wells': row[5],
                'total_oil': row[6],
                'total_gas': row[7],
                'total_boe': row[8],
                'months_prod': row[9]
            }
        })
    
    leases_geojson = {
        'type': 'FeatureCollection',
        'features': features
    }
    
    with open('data/geojson/leases.geojson', 'w') as f:
        json.dump(leases_geojson, f)
    
    logger.info(f"✓ Exported {len(features):,} leases")
    
    # Export sections
    logger.info("Exporting sections...")
    sections = conn.execute("""
        SELECT 
            ST_AsGeoJSON(geometry) as geometry,
            abstract_id,
            survey_name,
            block_info
        FROM sections
    """).fetchall()
    
    features = []
    for row in sections:
        features.append({
            'type': 'Feature',
            'geometry': json.loads(row[0]),
            'properties': {
                'abstract_id': row[1],
                'survey': row[2],
                'block': row[3]
            }
        })
    
    sections_geojson = {
        'type': 'FeatureCollection',
        'features': features
    }
    
    with open('data/geojson/sections.geojson', 'w') as f:
        json.dump(sections_geojson, f)
    
    logger.info(f"✓ Exported {len(features):,} sections")
    
    # Export top parcels (subset)
    logger.info("Exporting parcel subset (top 2000 by area)...")
    parcels = conn.execute("""
        SELECT 
            ST_AsGeoJSON(geometry) as geometry,
            parcel_id,
            address,
            CAST(acres AS DOUBLE) as acres,
            land_use
        FROM parcels
        ORDER BY acres DESC
        LIMIT 2000
    """).fetchall()
    
    features = []
    for row in parcels:
        features.append({
            'type': 'Feature',
            'geometry': json.loads(row[0]),
            'properties': {
                'parcel_id': row[1],
                'address': row[2],
                'acres': row[3],
                'land_use': row[4]
            }
        })
    
    parcels_geojson = {
        'type': 'FeatureCollection',
        'features': features
    }
    
    with open('data/geojson/parcels.geojson', 'w') as f:
        json.dump(parcels_geojson, f)
    
    logger.info(f"✓ Exported {len(features):,} parcels")
    
    conn.close()
    
    logger.info("\n✓ All exports complete!")
    logger.info("Files saved to: data/geojson/")
    
    # Show file sizes
    for filename in ['leases.geojson', 'sections.geojson', 'parcels.geojson']:
        path = f'data/geojson/{filename}'
        size = os.path.getsize(path) / (1024 * 1024)
        logger.info(f"  {filename}: {size:.1f} MB")


if __name__ == "__main__":
    export_to_geojson()