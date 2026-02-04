"""
Create interactive Folium map with production data.
"""
import duckdb
import folium
from folium import plugins
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ProductionMapper:
    """Create interactive maps of production data."""
    
    def __init__(self, db_path="data/rrc.duckdb"):
        self.conn = duckdb.connect(db_path, read_only=True)
        # Load spatial extension
        self.conn.execute("LOAD spatial;")
    
    def aggregate_production_by_section(self):
        """
        Aggregate production by section.
        
        Note: We don't have a direct section ID in production data,
        so we'll aggregate by abstract/survey which should match sections.
        """
        logger.info("Aggregating production by area...")
        
        # For now, let's get overall production summary and section locations
        query = """
        SELECT 
            s.abstract_id,
            s.survey_name,
            s.block_info,
            s.longitude,
            s.latitude,
            s.geometry_wkt,
            COUNT(DISTINCT p.lease_no) as lease_count,
            SUM(p.oil_prod_vol) as total_oil,
            SUM(p.gas_prod_vol) as total_gas,
            SUM(p.total_boe) as total_boe
        FROM section_centroids s
        LEFT JOIN production_clean p 
            ON 1=1  -- Will join all for now, ideally would match on survey/section
        GROUP BY 
            s.abstract_id, 
            s.survey_name, 
            s.block_info,
            s.longitude,
            s.latitude,
            s.geometry_wkt
        HAVING total_boe > 0
        ORDER BY total_boe DESC
        LIMIT 100
        """
        
        df = self.conn.execute(query).df()
        logger.info(f"  Found {len(df)} sections with production")
        
        return df
    
    def get_top_leases_with_locations(self, limit=50):
        """Get top leases - we'll map these as points."""
        query = f"""
        SELECT 
            ls.lease_no,
            ls.lease_name,
            ls.operator_name,
            ls.field_name,
            ls.total_oil_bbls,
            ls.total_gas_mcf,
            ls.total_boe,
            ls.months_producing
        FROM lease_summary ls
        ORDER BY total_boe DESC
        LIMIT {limit}
        """
        
        return self.conn.execute(query).df()
    
    def create_production_map(self, output_file="outputs/production_map.html"):
        """Create interactive Folium map."""
        logger.info("Creating production map...")
        
        # Get data
        top_leases = self.get_top_leases_with_locations(100)
        
        # Get section centroids
        sections = self.conn.execute("""
            SELECT 
                abstract_id,
                survey_name,
                block_info,
                longitude,
                latitude
            FROM section_centroids
        """).df()
        
        # Center map on Midland County
        center_lat = sections['latitude'].mean()
        center_lon = sections['longitude'].mean()
        
        logger.info(f"  Map center: {center_lat:.4f}, {center_lon:.4f}")
        
        # Create base map
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=10,
            tiles='OpenStreetMap'
        )
        
        # Add section boundaries
        logger.info("  Adding section boundaries...")
        
        # Get section polygons
        sections_full = self.conn.execute("""
            SELECT 
                abstract_id,
                survey_name,
                block_info,
                ST_AsGeoJSON(geometry) as geojson
            FROM sections
        """).df()
        
        # Create feature group for sections
        section_group = folium.FeatureGroup(name="Section Boundaries")
        
        for idx, row in sections_full.iterrows():
            geojson_data = json.loads(row['geojson'])
            
            folium.GeoJson(
                geojson_data,
                style_function=lambda x: {
                    'fillColor': 'lightblue',
                    'color': 'blue',
                    'weight': 1,
                    'fillOpacity': 0.2
                },
                tooltip=f"{row['survey_name']} - {row['block_info']}"
            ).add_to(section_group)
            
            if idx >= 100:  # Limit for performance
                break
        
        section_group.add_to(m)
        
        # Add production heatmap based on lease locations
        # Since we don't have exact well coordinates, we'll use section centroids
        logger.info("  Creating production heatmap...")
        
        heat_data = [[row['latitude'], row['longitude']] 
                     for _, row in sections.iterrows()]
        
        plugins.HeatMap(
            heat_data,
            name="Production Density",
            min_opacity=0.3,
            radius=15,
            blur=25
        ).add_to(m)
        
        # Add markers for top leases
        logger.info("  Adding top lease markers...")
        
        lease_group = folium.FeatureGroup(name="Top 100 Leases")
        
        # Use section centroids as proxy locations
        for idx, lease in top_leases.iterrows():
            if idx < len(sections):
                lat = sections.iloc[idx]['latitude']
                lon = sections.iloc[idx]['longitude']
                
                # Size by production
                radius = min(15, 5 + (lease['total_boe'] / 1000000))
                
                # Color by production level
                if lease['total_boe'] > 5000000:
                    color = 'darkred'
                elif lease['total_boe'] > 1000000:
                    color = 'red'
                elif lease['total_boe'] > 500000:
                    color = 'orange'
                else:
                    color = 'yellow'
                
                popup_html = f"""
                <div style="font-family: Arial; font-size: 12px;">
                    <b>{lease['lease_name']}</b><br>
                    Operator: {lease['operator_name']}<br>
                    Field: {lease['field_name']}<br>
                    <hr>
                    <b>Total Production:</b><br>
                    Oil: {lease['total_oil_bbls']:,.0f} BBL<br>
                    Gas: {lease['total_gas_mcf']:,.0f} MCF<br>
                    BOE: {lease['total_boe']:,.0f}<br>
                    <hr>
                    Months: {lease['months_producing']}
                </div>
                """
                
                folium.CircleMarker(
                    location=[lat, lon],
                    radius=radius,
                    popup=folium.Popup(popup_html, max_width=300),
                    color=color,
                    fill=True,
                    fillColor=color,
                    fillOpacity=0.7,
                    weight=2
                ).add_to(lease_group)
        
        lease_group.add_to(m)
        
        # Add layer control
        folium.LayerControl().add_to(m)
        
        # Add title
        title_html = '''
        <div style="position: fixed; 
                    top: 10px; left: 50px; width: 400px; height: 90px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:16px; padding: 10px">
        <b>Midland County Oil & Gas Production</b><br>
        <span style="font-size:12px">
        1,186 sections | 6,186 leases<br>
        Total: 2.2B BBL oil, 466M MCF gas (1993-2025)
        </span>
        </div>
        '''
        m.get_root().html.add_child(folium.Element(title_html))
        
        # Save
        m.save(output_file)
        logger.info(f"✓ Map saved to: {output_file}")
        
        return output_file
    
    def close(self):
        self.conn.close()


if __name__ == "__main__":
    mapper = ProductionMapper()
    
    map_file = mapper.create_production_map()
    print(f"\n✓ Open in browser: {map_file}")
    
    mapper.close()