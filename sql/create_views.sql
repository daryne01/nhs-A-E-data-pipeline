-- NHS A&E + Weather Pipeline - Database Schema
-- Tables are created by SQLAlchemy during load, but this file
-- documents the schema and creates analytical views.

-- Analytical view: Monthly weather impact on A&E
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

-- Analytical view: Extreme weather vs normal
CREATE OR REPLACE VIEW v_extreme_weather_summary AS
SELECT
    CASE
        WHEN is_heatwave THEN 'Heatwave'
        WHEN is_cold_snap THEN 'Cold Snap'
        ELSE 'Normal'
    END AS weather_type,
    COUNT(*) AS num_records,
    ROUND(AVG(total_attendances)::numeric, 0) AS avg_attendances,
    ROUND(AVG(pct_within_4hrs)::numeric, 2) AS avg_pct_within_4hrs,
    ROUND(AVG(over_12hr_waits)::numeric, 1) AS avg_12hr_waits
FROM ae_weather_merged
WHERE tmean IS NOT NULL
GROUP BY weather_type;

-- Example queries:

-- Top 10 hospitals by average monthly attendances
-- SELECT hospital_name, ROUND(AVG(total_attendances)) as avg_monthly
-- FROM ae_weather_merged
-- GROUP BY hospital_name
-- ORDER BY avg_monthly DESC LIMIT 10;

-- Correlation: temperature vs attendances by month
-- SELECT month, ROUND(AVG(tmean)::numeric, 1) as avg_temp,
--        ROUND(AVG(total_attendances)::numeric, 0) as avg_attendances
-- FROM ae_weather_merged WHERE tmean IS NOT NULL
-- GROUP BY month ORDER BY month;
