"""
Load: Insert transformed data into PostgreSQL database.
Creates separate tables for A&E attendances, weather data, and the merged dataset.
"""

import os
import time
import pandas as pd
from sqlalchemy import create_engine, text
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

PROCESSED_DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'processed')

# Database connection (from environment variables or defaults)
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = os.getenv('DB_PORT', '5432')
DB_NAME = os.getenv('DB_NAME', 'nhs_ae_db')
DB_USER = os.getenv('DB_USER', 'nhs_user')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'nhs_password')


def get_engine():
    """Create SQLAlchemy database engine."""
    url = f'postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'
    return create_engine(url)


def wait_for_db(engine, max_retries=10, delay=3):
    """Wait for PostgreSQL to be ready (useful in Docker)."""
    for attempt in range(max_retries):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                logger.info("Database connection: OK")
                return True
        except Exception:
            logger.info(f"Waiting for database... ({attempt + 1}/{max_retries})")
            time.sleep(delay)

    logger.error("Could not connect to database.")
    return False


def load_table(df: pd.DataFrame, table_name: str, engine):
    """Load a DataFrame into PostgreSQL."""
    logger.info(f"  Loading {len(df)} rows into '{table_name}'...")
    df.to_sql(table_name, engine, if_exists='replace', index=False, method='multi', chunksize=500)

    # Verify
    with engine.connect() as conn:
        count = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
    logger.info(f"  '{table_name}': {count} rows loaded")
    return count


def create_views(engine):
    """Create analytical views for easy querying."""
    views = {
        'v_monthly_weather_impact': """
            CREATE OR REPLACE VIEW v_monthly_weather_impact AS
            SELECT
                date,
                year,
                month,
                nearest_station,
                tmean,
                tmax,
                tmin,
                rainfall_mm,
                is_heatwave,
                is_cold_snap,
                COUNT(DISTINCT hospital_name) AS num_hospitals,
                SUM(total_attendances) AS total_attendances,
                AVG(total_attendances) AS avg_attendances_per_hospital,
                AVG(pct_within_4hrs) AS avg_pct_within_4hrs,
                SUM(over_12hr_waits) AS total_12hr_waits
            FROM ae_weather_merged
            WHERE tmean IS NOT NULL
            GROUP BY date, year, month, nearest_station, tmean, tmax, tmin,
                     rainfall_mm, is_heatwave, is_cold_snap
            ORDER BY date;
        """,
        'v_extreme_weather_summary': """
            CREATE OR REPLACE VIEW v_extreme_weather_summary AS
            SELECT
                CASE
                    WHEN is_heatwave THEN 'Heatwave'
                    WHEN is_cold_snap THEN 'Cold Snap'
                    ELSE 'Normal'
                END AS weather_type,
                COUNT(*) AS num_records,
                AVG(total_attendances) AS avg_attendances,
                AVG(pct_within_4hrs) AS avg_pct_within_4hrs,
                AVG(over_12hr_waits) AS avg_12hr_waits
            FROM ae_weather_merged
            WHERE tmean IS NOT NULL
            GROUP BY weather_type;
        """
    }

    with engine.connect() as conn:
        for name, sql in views.items():
            conn.execute(text(sql))
            conn.commit()
            logger.info(f"  Created view: {name}")


def load_all():
    """Load all processed data into PostgreSQL."""
    logger.info("=" * 50)
    logger.info("  LOAD: Writing data to PostgreSQL")
    logger.info("=" * 50)

    engine = get_engine()
    if not wait_for_db(engine):
        return

    # Load each processed dataset
    datasets = {
        'ae_attendances': 'ae_attendances_clean.csv',
        'weather': 'weather_clean.csv',
        'ae_weather_merged': 'ae_weather_merged.csv',
    }

    for table_name, filename in datasets.items():
        filepath = os.path.join(PROCESSED_DATA_DIR, filename)
        if os.path.exists(filepath):
            df = pd.read_csv(filepath)
            load_table(df, table_name, engine)
        else:
            logger.warning(f"  File not found: {filepath}")

    # Create analytical views
    logger.info("\nCreating analytical views...")
    create_views(engine)

    logger.info("\nLoad complete!")


if __name__ == "__main__":
    load_all()
