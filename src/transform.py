"""
Transform: Clean and join data from 3 sources.
    1. Clean A&E attendance data
    2. Clean hospital directory (fill missing lat/lon)
    3. Parse Met Office weather station data
    4. Match each hospital to nearest weather station using coordinates
    5. Join everything into a single analytical dataset
"""

import os
import re
import glob
import numpy as np
import pandas as pd
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

RAW_DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')
PROCESSED_DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'processed')

# Weather station coordinates (must match extract.py)
STATION_COORDS = {
    "heathrow": (51.479, -0.449),
    "manchester": (53.357, -2.263),
    "oxford": (51.761, -1.262),
    "cambridge": (52.245, 0.103),
    "durham": (54.768, -1.585),
    "hurn": (50.778, -1.835),
    "shawbury": (52.859, -2.000),
    "bradford": (53.813, -1.772),
}


# ──────────────────────────────────────────────
# 1. CLEAN A&E ATTENDANCE DATA
# ──────────────────────────────────────────────

def clean_ae_data(filepath: str) -> pd.DataFrame:
    """Clean A&E attendance data from Kaggle dataset."""
    logger.info("Cleaning A&E attendance data...")
    df = pd.read_csv(filepath)

    # Drop unnamed index column
    if 'Unnamed: 0' in df.columns:
        df.drop(columns=['Unnamed: 0'], inplace=True)

    # Parse date
    df['date'] = pd.to_datetime(df['date'])
    df['year'] = df['date'].dt.year
    df['month'] = df['date'].dt.month

    # Clean hospital name
    df['Name'] = df['Name'].str.strip().str.title()

    # Drop rows with missing hospital name
    df.dropna(subset=['Name'], inplace=True)

    # Rename columns to be cleaner
    df.rename(columns={
        'Name': 'hospital_name',
        'Total attendances': 'total_attendances',
        'Type 1 Departments - Major A&E': 'type1_attendances',
        'Type 2 Departments - Single Specialty': 'type2_attendances',
        'Type 3 Departments - Other A&E/Minor Injury Unit': 'type3_attendances',
        'Type 1 Departments - 4 hours to decision': 'type1_breaches',
        'Type 2 Departments - 4 hours to decision': 'type2_breaches',
        'Type 3 Departments - 4 hours to decision': 'type3_breaches',
        'Percentage in 4 hours or less (all)': 'pct_within_4hrs',
        'Emergency Admissions via Type 1 A&E in 4 hours': 'emergency_admissions_type1',
        'Emergency Admissions via Type 2 A&E in 4 hours': 'emergency_admissions_type2',
        'Emergency Admissions via Type 3 and 4 A&E in 4 hours': 'emergency_admissions_type3',
        'Other Emergency admissions (i.e not via A&E)': 'other_emergency_admissions',
        'Number of patients spending >12 hours from decision to admit to admission': 'over_12hr_waits',
    }, inplace=True)

    logger.info(f"  A&E data: {len(df)} rows, {df['hospital_name'].nunique()} hospitals")
    logger.info(f"  Date range: {df['date'].min()} to {df['date'].max()}")
    return df


# ──────────────────────────────────────────────
# 2. CLEAN HOSPITAL DIRECTORY
# ──────────────────────────────────────────────

def clean_hospital_data(filepath: str) -> pd.DataFrame:
    """Clean hospital directory to get missing lat/lon coordinates."""
    logger.info("Cleaning hospital directory...")
    df = pd.read_csv(filepath, encoding='latin-1')

    # Keep only relevant columns
    cols = ['OrganisationName', 'City', 'County', 'Postcode', 'Latitude', 'Longitude', 'Sector']
    df = df[[c for c in cols if c in df.columns]].copy()

    df.rename(columns={
        'OrganisationName': 'hospital_name',
        'City': 'city',
        'County': 'county',
        'Postcode': 'postcode',
        'Latitude': 'lat',
        'Longitude': 'lon',
        'Sector': 'sector',
    }, inplace=True)

    # Clean hospital name to match A&E data format
    df['hospital_name'] = df['hospital_name'].str.strip().str.title()

    # Keep only rows with valid coordinates
    df.dropna(subset=['lat', 'lon'], inplace=True)

    logger.info(f"  Hospital directory: {len(df)} hospitals with coordinates")
    return df


# ──────────────────────────────────────────────
# 3. PARSE MET OFFICE WEATHER DATA
# ──────────────────────────────────────────────

def parse_weather_file(filepath: str, station_name: str) -> pd.DataFrame:
    """
    Parse Met Office historic station data text file.

    These files have a fixed-width format with header rows, then monthly data:
        yyyy  mm   tmax    tmin      af    rain     sun
    """
    logger.info(f"  Parsing weather: {station_name}")

    rows = []
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    for line in lines:
        line = line.strip()
        if not line:
            continue

        # Remove provisional markers and estimated data markers
        clean_line = line.replace('*', '').replace('#', '').replace('Provisional', '')

        # Try to match data rows: year month tmax tmin af rain sun
        parts = clean_line.split()
        if len(parts) < 6:
            continue

        try:
            year = int(parts[0])
            month = int(parts[1])
            if year < 1900 or year > 2030 or month < 1 or month > 12:
                continue
        except (ValueError, IndexError):
            continue

        # Parse numeric values, handling '---' as missing
        def safe_float(val):
            try:
                val = val.replace('---', '')
                return float(val) if val else None
            except ValueError:
                return None

        row = {
            'year': year,
            'month': month,
            'tmax': safe_float(parts[2]) if len(parts) > 2 else None,
            'tmin': safe_float(parts[3]) if len(parts) > 3 else None,
            'air_frost_days': safe_float(parts[4]) if len(parts) > 4 else None,
            'rainfall_mm': safe_float(parts[5]) if len(parts) > 5 else None,
            'sunshine_hrs': safe_float(parts[6]) if len(parts) > 6 else None,
            'station': station_name,
        }
        rows.append(row)

    df = pd.DataFrame(rows)

    # Calculate mean temperature
    if 'tmax' in df.columns and 'tmin' in df.columns:
        df['tmean'] = ((df['tmax'] + df['tmin']) / 2).round(1)

    # Flag extreme temperatures
    if 'tmean' in df.columns:
        df['is_heatwave'] = df['tmean'] > df['tmean'].quantile(0.95)
        df['is_cold_snap'] = df['tmean'] < df['tmean'].quantile(0.05)

    logger.info(f"    {station_name}: {len(df)} monthly records ({df['year'].min()}-{df['year'].max()})")
    return df


def parse_all_weather() -> pd.DataFrame:
    """Parse all downloaded weather station files."""
    logger.info("Parsing Met Office weather data...")
    weather_dir = os.path.join(RAW_DATA_DIR, 'weather')
    all_weather = []

    for filepath in sorted(glob.glob(os.path.join(weather_dir, '*.txt'))):
        station_name = os.path.splitext(os.path.basename(filepath))[0]
        df = parse_weather_file(filepath, station_name)
        if not df.empty:
            all_weather.append(df)

    if not all_weather:
        logger.warning("No weather data parsed!")
        return pd.DataFrame()

    combined = pd.concat(all_weather, ignore_index=True)
    logger.info(f"  Total weather records: {len(combined)}")
    return combined


# ──────────────────────────────────────────────
# 4. GEOGRAPHIC MATCHING (Haversine distance)
# ──────────────────────────────────────────────

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance in km between two lat/lon points."""
    R = 6371  # Earth radius in km
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return R * 2 * np.arcsin(np.sqrt(a))


def find_nearest_station(lat, lon) -> str:
    """Find the nearest weather station for a given hospital location."""
    if pd.isna(lat) or pd.isna(lon):
        return None

    min_dist = float('inf')
    nearest = None
    for station, (slat, slon) in STATION_COORDS.items():
        dist = haversine_distance(lat, lon, slat, slon)
        if dist < min_dist:
            min_dist = dist
            nearest = station

    return nearest


# ──────────────────────────────────────────────
# 5. JOIN EVERYTHING TOGETHER
# ──────────────────────────────────────────────

def fill_missing_coordinates(ae_df: pd.DataFrame, hospital_df: pd.DataFrame) -> pd.DataFrame:
    """Use hospital directory to fill missing lat/lon in A&E data."""
    logger.info("Filling missing coordinates from hospital directory...")
    missing_before = ae_df['lat'].isna().sum()

    # Create a lookup from hospital directory
    hospital_lookup = hospital_df.groupby('hospital_name').first()[['lat', 'lon']]

    # Fill missing coordinates
    for idx, row in ae_df[ae_df['lat'].isna()].iterrows():
        if row['hospital_name'] in hospital_lookup.index:
            ae_df.at[idx, 'lat'] = hospital_lookup.at[row['hospital_name'], 'lat']
            ae_df.at[idx, 'lon'] = hospital_lookup.at[row['hospital_name'], 'lon']

    missing_after = ae_df['lat'].isna().sum()
    logger.info(f"  Filled {missing_before - missing_after} missing coordinates")
    logger.info(f"  Remaining missing: {missing_after}")
    return ae_df


def transform_all() -> pd.DataFrame:
    """Run the full transformation pipeline."""
    logger.info("=" * 50)
    logger.info("  TRANSFORM: Cleaning and joining all data sources")
    logger.info("=" * 50)

    os.makedirs(PROCESSED_DATA_DIR, exist_ok=True)

    # 1. Clean A&E data
    ae_path = os.path.join(RAW_DATA_DIR, 'AE_attendances_england_monthly.csv')
    ae_df = clean_ae_data(ae_path)

    # 2. Clean hospital directory
    hospital_path = os.path.join(RAW_DATA_DIR, 'Hospital.csv')
    hospital_df = clean_hospital_data(hospital_path)

    # 3. Fill missing coordinates
    ae_df = fill_missing_coordinates(ae_df, hospital_df)

    # 4. Match each hospital to nearest weather station
    logger.info("Matching hospitals to nearest weather stations...")
    ae_df['nearest_station'] = ae_df.apply(
        lambda row: find_nearest_station(row['lat'], row['lon']), axis=1
    )
    station_counts = ae_df['nearest_station'].value_counts()
    logger.info(f"  Station assignments:\n{station_counts.to_string()}")

    # 5. Parse weather data
    weather_df = parse_all_weather()

    # 6. Join A&E data with weather data
    logger.info("Joining A&E data with weather data...")
    merged = ae_df.merge(
        weather_df,
        left_on=['year', 'month', 'nearest_station'],
        right_on=['year', 'month', 'station'],
        how='left'
    )

    # Drop rows with no weather data
    weather_matched = merged['tmean'].notna().sum()
    logger.info(f"  Weather data matched: {weather_matched}/{len(merged)} rows ({weather_matched / len(merged) * 100:.1f}%)")

    # 7. Save outputs
    # Save merged dataset
    merged_path = os.path.join(PROCESSED_DATA_DIR, 'ae_weather_merged.csv')
    merged.to_csv(merged_path, index=False)
    logger.info(f"\nSaved merged dataset: {merged_path}")
    logger.info(f"  Final shape: {merged.shape[0]} rows × {merged.shape[1]} columns")

    # Save cleaned individual datasets too
    ae_df.to_csv(os.path.join(PROCESSED_DATA_DIR, 'ae_attendances_clean.csv'), index=False)
    weather_df.to_csv(os.path.join(PROCESSED_DATA_DIR, 'weather_clean.csv'), index=False)

    return merged


if __name__ == "__main__":
    df = transform_all()
    print(f"\nFinal dataset sample:")
    print(df[['date', 'hospital_name', 'total_attendances', 'nearest_station', 'tmean', 'rainfall_mm']].head(10))
