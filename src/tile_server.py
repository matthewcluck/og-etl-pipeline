"""
Vector tile server using DuckDB ST_AsMVT.
"""
from flask import Flask, Response, send_file
from flask_cors import CORS
import duckdb
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# Database connection
DB_PATH = "data/rrc.duckdb"


def get_connection():
    """Get DuckDB connection with spatial extension."""
    conn = duckdb.connect(DB_PATH, read_only=True)
    conn.execute("LOAD spatial;")
    return conn


@app.route('/tiles/leases/<int:z>/<int:x>/<int:y>.mvt')
def leases_tile(z, x, y):
    """Generate vector tile for lease locations."""
    conn = get_connection()
    
    try:
        query = """
        WITH tile_bounds AS (
            SELECT ST_Extent(ST_TileEnvelope(?, ?, ?)) AS bbox
        ),
        features AS (
            SELECT
                {
                    'geometry': ST_AsMVTGeom(
                        ST_Transform(
                            ST_Point(longitude, latitude),
                            'EPSG:4326',
                            'EPSG:3857',
                            true
                        ),
                        (SELECT bbox FROM tile_bounds),
                        4096,
                        256,
                        false
                    ),
                    'lease_no': CAST(lease_no AS INTEGER),
                    'lease_name': lease_name,
                    'operator': operator_name,
                    'field': field_name,
                    'total_boe': CAST(total_boe AS BIGINT),
                    'total_oil': CAST(total_oil_bbls AS BIGINT),
                    'total_gas': CAST(total_gas_mcf AS BIGINT),
                    'well_count': CAST(well_count AS INTEGER),
                    'active_wells': CAST(active_wells AS INTEGER),
                    'months_prod': CAST(months_producing AS INTEGER)
                } AS feature
            FROM lease_locations
            WHERE ST_Within(
                ST_Transform(
                    ST_Point(longitude, latitude),
                    'EPSG:4326',
                    'EPSG:3857',
                    true
                ),
                ST_TileEnvelope(?, ?, ?)
            )
            AND total_boe > 0
        )
        SELECT ST_AsMVT(feature, 'leases', 4096, 'geometry') AS mvt
        FROM features
        WHERE feature.geometry IS NOT NULL
        """
        
        result = conn.execute(query, [z, x, y, z, x, y]).fetchone()
        conn.close()
        
        if result and result[0]:
            return Response(result[0], mimetype='application/x-protobuf')
        else:
            return Response(b'', mimetype='application/x-protobuf')
            
    except Exception as e:
        logger.error(f"Error generating lease tile {z}/{x}/{y}: {e}")
        conn.close()
        return Response(b'', mimetype='application/x-protobuf', status=500)


@app.route('/tiles/sections/<int:z>/<int:x>/<int:y>.mvt')
def sections_tile(z, x, y):
    """Generate vector tile for section boundaries."""
    conn = get_connection()
    
    try:
        query = """
        WITH tile_bounds AS (
            SELECT ST_Extent(ST_TileEnvelope(?, ?, ?)) AS bbox
        ),
        features AS (
            SELECT
                {
                    'geometry': ST_AsMVTGeom(
                        ST_Transform(
                            geometry,
                            'EPSG:4326',
                            'EPSG:3857',
                            true
                        ),
                        (SELECT bbox FROM tile_bounds),
                        4096,
                        64,
                        true
                    ),
                    'abstract_id': abstract_id,
                    'survey': survey_name,
                    'block': block_info
                } AS feature
            FROM sections
            WHERE ST_Intersects(
                ST_Transform(geometry, 'EPSG:4326', 'EPSG:3857', true),
                ST_TileEnvelope(?, ?, ?)
            )
        )
        SELECT ST_AsMVT(feature, 'sections', 4096, 'geometry') AS mvt
        FROM features
        WHERE feature.geometry IS NOT NULL
        """
        
        result = conn.execute(query, [z, x, y, z, x, y]).fetchone()
        conn.close()
        
        if result and result[0]:
            return Response(result[0], mimetype='application/x-protobuf')
        else:
            return Response(b'', mimetype='application/x-protobuf')
            
    except Exception as e:
        logger.error(f"Error generating section tile {z}/{x}/{y}: {e}")
        conn.close()
        return Response(b'', mimetype='application/x-protobuf', status=500)


@app.route('/tiles/parcels/<int:z>/<int:x>/<int:y>.mvt')
def parcels_tile(z, x, y):
    """Generate vector tile for BLM parcels."""
    conn = get_connection()
    
    try:
        # First check if parcels table exists
        has_parcels = conn.execute("""
            SELECT COUNT(*) FROM information_schema.tables 
            WHERE table_name = 'parcels'
        """).fetchone()[0] > 0
        
        if not has_parcels:
            conn.close()
            return Response(b'', mimetype='application/x-protobuf')
        
        query = """
        WITH tile_bounds AS (
            SELECT ST_Extent(ST_TileEnvelope(?, ?, ?)) AS bbox
        ),
        features AS (
            SELECT
                {
                    'geometry': ST_AsMVTGeom(
                        ST_Transform(
                            ST_SimplifyPreserveTopology(geometry, 0.0001),
                            'EPSG:4326',
                            'EPSG:3857',
                            true
                        ),
                        (SELECT bbox FROM tile_bounds),
                        4096,
                        64,
                        true
                    ),
                    'parcel_id': parcel_id,
                    'address': COALESCE(address, 'N/A'),
                    'acres': CAST(acres AS DOUBLE),
                    'land_use': CAST(land_use AS INTEGER)
                } AS feature
            FROM parcels
            WHERE ST_Intersects(
                ST_Transform(geometry, 'EPSG:4326', 'EPSG:3857', true),
                ST_TileEnvelope(?, ?, ?)
            )
        )
        SELECT ST_AsMVT(feature, 'parcels', 4096, 'geometry') AS mvt
        FROM features
        WHERE feature.geometry IS NOT NULL
        """
        
        result = conn.execute(query, [z, x, y, z, x, y]).fetchone()
        conn.close()
        
        if result and result[0]:
            return Response(result[0], mimetype='application/x-protobuf')
        else:
            return Response(b'', mimetype='application/x-protobuf')
            
    except Exception as e:
        logger.error(f"Error generating parcel tile {z}/{x}/{y}: {e}")
        conn.close()
        return Response(b'', mimetype='application/x-protobuf', status=500)

@app.route('/')
def index():
    """Serve the map interface."""
    return send_file('../outputs/vector_map.html')


@app.route('/health')
def health():
    """Health check endpoint."""
    return {'status': 'ok', 'database': DB_PATH}


if __name__ == '__main__':
    logger.info("Starting DuckDB Vector Tile Server...")
    logger.info(f"Database: {DB_PATH}")
    logger.info("Available endpoints:")
    logger.info("  - http://localhost:5000/")
    logger.info("  - http://localhost:5000/tiles/leases/{z}/{x}/{y}.mvt")
    logger.info("  - http://localhost:5000/tiles/sections/{z}/{x}/{y}.mvt")
    logger.info("  - http://localhost:5000/tiles/parcels/{z}/{x}/{y}.mvt")
    
    app.run(debug=True, port=5000)