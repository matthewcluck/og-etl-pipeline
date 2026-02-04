import pandas as pd
from pathlib import Path

DATA_DIR = Path("data/raw")

# Check the HUGE production file
file = DATA_DIR / "OG_COUNTY_LEASE_CYCLE_DATA_TABLE.dsv"

print(f"Reading: {file.name}")
print(f"Size: {file.stat().st_size / 1024 / 1024 / 1024:.2f} GB")
print("=" * 60)

# Read just first 10 rows to see structure
df = pd.read_csv(file, delimiter='}', nrows=10, encoding='latin1')

print(f"✓ Columns: {len(df.columns)}")
print("\nColumn names:")
for i, col in enumerate(df.columns, 1):
    print(f"  {i:2d}. {col}")

print("\n" + "=" * 60)
print("Sample data (first 3 rows):")
print(df.head(3).to_string())

# Check for Midland data
print("\n" + "=" * 60)
print("Checking for Midland County...")

# Read more rows and filter
df_sample = pd.read_csv(file, delimiter='}', nrows=100000, encoding='latin1')

if 'COUNTY_NAME' in df_sample.columns:
    midland = df_sample[df_sample['COUNTY_NAME'] == 'MIDLAND']
    print(f"✓ Found {len(midland)} Midland records in first 100k rows")
    
    if len(midland) > 0:
        print("\nSample Midland data:")
        print(midland.head(2).to_string())