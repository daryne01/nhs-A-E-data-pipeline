# NHS A&E + Weather Data Pipeline

## Does extreme weather cause A&E spikes?

A multi-source ETL pipeline that combines **NHS A&E attendance data** (27,000+ records across 709 hospitals) with **Met Office weather data** (8 stations, 10+ years) to analyse whether temperature extremes — heatwaves and cold snaps — drive increases in emergency department visits.

## Architecture

```
                    ┌──────────────────────┐
                    │    DATA SOURCES      │
                    └──────┬───────────────┘
                           │
          ┌────────────────┼────────────────┐
          ▼                ▼                ▼
   ┌─────────────┐  ┌───────────┐  ┌──────────────┐
   │ NHS A&E     │  │ Hospital  │  │  Met Office  │
   │ Attendances │  │ Directory │  │  Weather API │
   │ (Kaggle CSV)│  │ (CSV)     │  │  (Auto-fetch)│
   └──────┬──────┘  └─────┬─────┘  └──────┬───────┘
          │               │               │
          └───────────────┼───────────────┘
                          ▼
                ┌───────────────────┐
                │    TRANSFORM      │
                │  • Clean data     │
                │  • Fill lat/lon   │
                │  • Haversine match│
                │  • Join sources   │
                └────────┬──────────┘
                         ▼
                ┌───────────────────┐
                │      LOAD         │
                │   PostgreSQL      │
                │  + Analytical     │
                │    Views          │
                └───────────────────┘
```

## Data Sources

| Source | Records | Description |
|--------|---------|-------------|
| [NHS A&E Attendances](https://www.kaggle.com/datasets/treich/ae-attendances-england) | 27,112 | Monthly attendance, wait times, admissions per hospital (2010–2020) |
| [NHS Hospital Directory](https://www.nhs.uk/about-us/nhs-website-datasets/) | 1,211 | Hospital names, postcodes, GPS coordinates |
| [Met Office Historic Stations](https://www.metoffice.gov.uk/research/climate/maps-and-data/historic-station-data) | ~8,000 | Monthly temp (max/min), rainfall, sunshine, frost days |

## Key Features

- **Multi-source ETL** — Combines 3 different data sources with different formats (CSV, fixed-width text)
- **Automatic weather download** — Pipeline fetches Met Office data without manual intervention
- **Geographic matching** — Uses Haversine formula to match each hospital to its nearest weather station
- **Extreme weather flagging** — Identifies heatwave and cold snap months using statistical thresholds
- **Docker containerisation** — Full stack runs with a single `docker-compose up` command
- **Analytical SQL views** — Pre-built queries for weather impact analysis

## Project Structure

```
nhs-ae-data-pipeline/
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── README.md
├── .gitignore
│
├── src/
│   ├── extract.py          # Download Met Office data, verify local files
│   ├── transform.py        # Clean, match, join all 3 sources
│   ├── load.py             # Load into PostgreSQL + create views
│   └── pipeline.py         # Orchestrates Extract → Transform → Load
│
├── sql/
│   └── create_views.sql    # Analytical view definitions
│
├── data/
│   ├── raw/                # Source data files
│   │   ├── AE_attendances_england_monthly.csv
│   │   ├── Hospital.csv
│   │   └── weather/        # Auto-downloaded (gitignored)
│   └── processed/          # Pipeline output (gitignored)
│
├── notebooks/
│   └── exploration.ipynb   # Data exploration & visualisation
│
└── tests/
    └── test_transform.py   # Unit tests for transform logic
```

## Tech Stack

| Tool | Purpose |
|------|---------|
| **Python** | ETL scripting |
| **pandas / NumPy** | Data transformation |
| **PostgreSQL** | Data warehouse |
| **Docker & Docker Compose** | Containerisation |
| **SQLAlchemy** | Database ORM |
| **requests** | HTTP data fetching |

## Getting Started

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed
- Place `AE_attendances_england_monthly.csv` and `Hospital.csv` in `data/raw/`

### Run the full pipeline

```bash
git clone https://github.com/daryne01/nhs-ae-data-pipeline.git
cd nhs-ae-data-pipeline

# Start everything (PostgreSQL + ETL pipeline)
docker-compose up --build
```

### Run steps individually

```bash
# Start database only
docker-compose up -d postgres

# Run each step
docker-compose run pipeline python src/extract.py
docker-compose run pipeline python src/transform.py
docker-compose run pipeline python src/load.py
```

### Run without Docker

```bash
pip install -r requirements.txt

# Make sure PostgreSQL is running locally, then:
python src/extract.py
python src/transform.py
python src/load.py

# Or run all at once:
python src/pipeline.py
```

### Run tests

```bash
python tests/test_transform.py
```

### Query the data

```bash
docker exec -it nhs_postgres psql -U nhs_user -d nhs_ae_db
```

```sql
-- Average A&E attendances during heatwaves vs normal weather
SELECT * FROM v_extreme_weather_summary;

-- Monthly trend: temperature vs attendances
SELECT month,
       ROUND(AVG(tmean)::numeric, 1) AS avg_temp,
       ROUND(AVG(total_attendances)::numeric, 0) AS avg_attendances
FROM ae_weather_merged
WHERE tmean IS NOT NULL
GROUP BY month
ORDER BY month;

-- Top 10 busiest hospitals
SELECT hospital_name, ROUND(AVG(total_attendances)) AS avg_monthly
FROM ae_weather_merged
GROUP BY hospital_name
ORDER BY avg_monthly DESC
LIMIT 10;
```

## How It Works

1. **Extract** — Checks that NHS CSV files are present locally; downloads monthly weather data from 8 Met Office stations across England.

2. **Transform** — Cleans A&E data (27K+ rows), fills missing hospital coordinates using the hospital directory, parses Met Office fixed-width text files, then uses the Haversine formula to match each hospital to its nearest weather station. Flags heatwave/cold snap months at the 95th/5th percentile. Joins everything into a single analytical dataset.

3. **Load** — Writes 3 tables to PostgreSQL (`ae_attendances`, `weather`, `ae_weather_merged`) and creates analytical views for quick querying.

## Future Improvements

- [ ] Add Apache Airflow for scheduled pipeline runs
- [ ] Migrate to Azure Data Factory + Azure SQL
- [ ] Add Streamlit dashboard for visualisation
- [ ] Include bank holiday data as an additional source
- [ ] Add data quality checks and alerting
- [ ] Implement incremental loading (append new months only)

## License

NHS data published under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Met Office data is Crown Copyright.
