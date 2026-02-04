"""
Create visualizations and dashboard from transformed data.
"""
import duckdb
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RRCVisualizer:
    """Create visualizations from RRC data."""
    
    def __init__(self, db_path="data/rrc.duckdb"):
        self.conn = duckdb.connect(db_path, read_only=True)
    
    def get_top_leases(self, limit=20):
        """Get top producing leases."""
        query = f"""
        SELECT * FROM lease_summary
        ORDER BY total_boe DESC
        LIMIT {limit}
        """
        return self.conn.execute(query).df()
    
    def get_production_trends(self):
        """Get monthly production trends."""
        query = """
        SELECT 
            cycle_date,
            SUM(oil_prod_vol) as total_oil,
            SUM(gas_prod_vol) as total_gas,
            SUM(total_boe) as total_boe
        FROM production_clean
        GROUP BY cycle_date
        ORDER BY cycle_date
        """
        return self.conn.execute(query).df()
    
    def get_operator_summary(self, limit=15):
        """Get production by operator."""
        query = f"""
        SELECT 
            operator_name,
            SUM(total_oil_bbls) as total_oil,
            SUM(total_gas_mcf) as total_gas,
            SUM(total_boe) as total_boe,
            COUNT(DISTINCT lease_no) as lease_count
        FROM lease_summary
        WHERE operator_name IS NOT NULL
        GROUP BY operator_name
        ORDER BY total_boe DESC
        LIMIT {limit}
        """
        return self.conn.execute(query).df()
    
    def create_dashboard(self, output_file="outputs/dashboard.html"):
        """Create interactive HTML dashboard."""
        logger.info("Creating dashboard...")
        
        # Get data
        trends = self.get_production_trends()
        top_leases = self.get_top_leases(20)
        operators = self.get_operator_summary(15)
        
        # Create subplots
        fig = make_subplots(
            rows=3, cols=2,
            subplot_titles=(
                'Midland County Production Over Time',
                'Top 20 Producing Leases (All Time)',
                'Production by Operator',
                'Oil vs Gas Production Trend'
            ),
            specs=[
                [{"colspan": 2}, None],
                [{"type": "bar"}, {"type": "bar"}],
                [{"colspan": 2}, None]
            ],
            vertical_spacing=0.12,
            horizontal_spacing=0.1
        )
        
        # 1. Production trend over time
        fig.add_trace(
            go.Scatter(
                x=trends['cycle_date'],
                y=trends['total_oil'],
                name='Oil (BBL)',
                line=dict(color='green', width=2)
            ),
            row=1, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=trends['cycle_date'],
                y=trends['total_gas'] / 1000,  # Convert to MMCF
                name='Gas (MMCF)',
                line=dict(color='blue', width=2),
                yaxis='y2'
            ),
            row=1, col=1
        )
        
        # 2. Top leases
        fig.add_trace(
            go.Bar(
                y=top_leases['lease_name'][::-1],
                x=top_leases['total_boe'][::-1],
                orientation='h',
                name='Total BOE',
                marker_color='darkgreen'
            ),
            row=2, col=1
        )
        
        # 3. Top operators
        fig.add_trace(
            go.Bar(
                y=operators['operator_name'][::-1],
                x=operators['total_boe'][::-1],
                orientation='h',
                name='Total BOE',
                marker_color='navy'
            ),
            row=2, col=2
        )
        
        # 4. Oil vs Gas comparison over time (recent 5 years)
        recent = trends[trends['cycle_date'] >= '2020-01-01']
        fig.add_trace(
            go.Scatter(
                x=recent['cycle_date'],
                y=recent['total_oil'],
                name='Oil',
                fill='tonexty',
                line=dict(color='darkgreen')
            ),
            row=3, col=1
        )
        
        # Update layout
        fig.update_layout(
            title_text="Midland County Oil & Gas Production Analysis",
            title_font_size=20,
            showlegend=True,
            height=1400,
            hovermode='x unified'
        )
        
        # Update axes
        fig.update_xaxes(title_text="Date", row=1, col=1)
        fig.update_yaxes(title_text="Oil Production (BBL)", row=1, col=1)
        
        fig.update_xaxes(title_text="Total BOE", row=2, col=1)
        fig.update_xaxes(title_text="Total BOE", row=2, col=2)
        
        fig.update_xaxes(title_text="Date", row=3, col=1)
        fig.update_yaxes(title_text="Production Volume", row=3, col=1)
        
        # Save
        fig.write_html(output_file)
        logger.info(f"✓ Dashboard saved to: {output_file}")
        
        return output_file
    
    def close(self):
        """Close database connection."""
        self.conn.close()


if __name__ == "__main__":
    viz = RRCVisualizer()
    
    # Show some stats
    print("\n" + "="*60)
    print("TOP 10 PRODUCING LEASES")
    print("="*60)
    print(viz.get_top_leases(10).to_string(index=False))
    
    print("\n" + "="*60)
    print("TOP 10 OPERATORS")
    print("="*60)
    print(viz.get_operator_summary(10).to_string(index=False))
    
    # Create dashboard
    dashboard_file = viz.create_dashboard()
    print(f"\n✓ Open in browser: {dashboard_file}")
    
    viz.close()