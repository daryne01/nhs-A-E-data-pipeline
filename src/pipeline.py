"""
Pipeline: Orchestrates the full ETL process.
    Extract (download weather data) → Transform (clean + join) → Load (PostgreSQL)
"""

import time
import logging
from extract import extract_all
from transform import transform_all
from load import load_all

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def run_pipeline():
    """Run the complete ETL pipeline."""
    start = time.time()

    logger.info("\n" + "=" * 60)
    logger.info("  NHS A&E + Weather Data Pipeline")
    logger.info("  Analysing the impact of weather on A&E attendances")
    logger.info("=" * 60)

    # Step 1: Extract
    logger.info("\n" + "-" * 40)
    sources = extract_all()

    # Step 2: Transform
    logger.info("\n" + "-" * 40)
    df = transform_all()
    if df.empty:
        logger.error("Transform produced no data. Aborting.")
        return

    # Step 3: Load
    logger.info("\n" + "-" * 40)
    load_all()

    # Summary
    elapsed = time.time() - start
    logger.info("\n" + "=" * 60)
    logger.info("  PIPELINE COMPLETE")
    logger.info(f"  Total rows loaded: {len(df)}")
    logger.info(f"  Time elapsed: {elapsed:.1f}s")
    logger.info("=" * 60)


if __name__ == "__main__":
    run_pipeline()
