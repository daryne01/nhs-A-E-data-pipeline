"""
Extract: Gather data from multiple sources.
    1. NHS A&E attendance data (local CSV from Kaggle)
    2. Hospital directory (local CSV)
    3. Met Office historic weather station data (downloaded automatically)
"""

import os
import requests
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

RAW_DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw')

# Met Office historic station data - free, no API key needed
# Stations are spread across England for geographic coverage
WEATHER_STATIONS = {
    "heathrow": {
        "url": "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/heathrowdata.txt",
        "lat": 51.479,
        "lon": -0.449,
        "region": "London"
    },
    "manchester": {
        "url": "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/ringwaydata.txt",
        "lat": 53.357,
        "lon": -2.263,
        "region": "North West"
    },
    "oxford": {
        "url": "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/oxforddata.txt",
        "lat": 51.761,
        "lon": -1.262,
        "region": "South East"
    },
    "cambridge": {
        "url": "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/cambridgedata.txt",
        "lat": 52.245,
        "lon": 0.103,
        "region": "East"
    },
    "durham": {
        "url": "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/durhamdata.txt",
        "lat": 54.768,
        "lon": -1.585,
        "region": "North East"
    },
    "hurn": {
        "url": "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/hurndata.txt",
        "lat": 50.778,
        "lon": -1.835,
        "region": "South West"
    },
    "shawbury": {
        "url": "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/shaboroughdata.txt",
        "lat": 52.859,
        "lon": -2.000,
        "region": "West Midlands"
    },
    "bradford": {
        "url": "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/bradforddata.txt",
        "lat": 53.813,
        "lon": -1.772,
        "region": "Yorkshire"
    },
}


def download_weather_station(name: str, url: str) -> str:
    """Download weather data for a single Met Office station."""
    os.makedirs(os.path.join(RAW_DATA_DIR, 'weather'), exist_ok=True)
    filepath = os.path.join(RAW_DATA_DIR, 'weather', f'{name}.txt')

    if os.path.exists(filepath):
        logger.info(f"  Weather data already exists: {name}")
        return filepath

    logger.info(f"  Downloading weather data: {name}")
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(response.text)

        logger.info(f"  Saved: {filepath} ({len(response.text) / 1024:.1f} KB)")
        return filepath

    except requests.RequestException as e:
        logger.error(f"  Failed to download {name}: {e}")
        return None


def check_local_files() -> dict:
    """Verify that local CSV data files exist."""
    files = {
        'ae_attendances': os.path.join(RAW_DATA_DIR, 'AE_attendances_england_monthly.csv'),
        'hospitals': os.path.join(RAW_DATA_DIR, 'Hospital.csv'),
    }

    for name, path in files.items():
        if os.path.exists(path):
            logger.info(f"  Found: {name}")
        else:
            logger.warning(f"  MISSING: {name} — expected at {path}")

    return files


def extract_all() -> dict:
    """Run all extraction steps."""
    logger.info("=" * 50)
    logger.info("  EXTRACT: Gathering data from all sources")
    logger.info("=" * 50)

    # 1. Check local CSV files exist
    logger.info("\n[1/2] Checking local data files...")
    local_files = check_local_files()

    # 2. Download weather data from Met Office
    logger.info("\n[2/2] Downloading Met Office weather station data...")
    weather_files = {}
    for name, info in WEATHER_STATIONS.items():
        filepath = download_weather_station(name, info['url'])
        if filepath:
            weather_files[name] = {
                'filepath': filepath,
                'lat': info['lat'],
                'lon': info['lon'],
                'region': info['region']
            }

    logger.info(f"\nExtraction complete:")
    logger.info(f"  Local files: {len(local_files)}")
    logger.info(f"  Weather stations downloaded: {len(weather_files)}/{len(WEATHER_STATIONS)}")

    return {
        'local_files': local_files,
        'weather_stations': weather_files
    }


if __name__ == "__main__":
    extract_all()
