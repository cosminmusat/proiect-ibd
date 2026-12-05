import time
import duckdb
from src.config import RAW_CELLS, PROC_CELLS, MCC_ROMANIA, MAX_CELL_RANGE_M


def process_opencellid():
    start = time.time()
    PROC_CELLS.parent.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect()

    query = f"""
    COPY (
        SELECT
            CASE
                WHEN radio = 'LTE' THEN '4G'
                WHEN radio = 'NR' THEN '5G'
                ELSE '2G_3G'
            END AS tech_tier,
            ROUND(lon, 4) AS lon,
            ROUND(lat, 4) AS lat,
            MAX(
                LEAST(
                    CASE
                        WHEN radio = 'LTE' AND range <= 1000 THEN 4500
                        WHEN radio = 'NR' AND range <= 1000 THEN 2500
                        ELSE GREATEST(range, 1500)
                    END,
                    {MAX_CELL_RANGE_M}
                )
            ) AS effective_range_m,
            SUM(samples) AS total_samples,
            COUNT(*) AS sector_count
        FROM read_csv(
            '{RAW_CELLS}',
            delim=',',
            compression='gzip',
            header=false,
            names=['radio', 'mcc', 'net', 'area', 'cell', 'unit', 'lon', 'lat', 'range', 'samples', 'changeable', 'created', 'updated', 'averageSignal'],
            types={{'radio': 'VARCHAR', 'mcc': 'VARCHAR', 'net': 'VARCHAR', 'area': 'VARCHAR', 'cell': 'VARCHAR', 'unit': 'VARCHAR', 'lon': 'DOUBLE', 'lat': 'DOUBLE', 'range': 'DOUBLE', 'samples': 'INTEGER'}},
            ignore_errors=true
        )
        WHERE try_cast(mcc AS INTEGER) = {MCC_ROMANIA}
          AND samples >= 1
          AND lon BETWEEN 20.0 AND 30.0
          AND lat BETWEEN 43.5 AND 48.5
        GROUP BY tech_tier, ROUND(lon, 4), ROUND(lat, 4)
    ) TO '{PROC_CELLS}' (FORMAT PARQUET, COMPRESSION 'ZSTD');
    """

    con.execute(query)

    stats = con.execute(f"""
        SELECT
            tech_tier,
            SUM(sector_count) AS raw_cells,
            COUNT(*) AS unique_towers,
            ROUND(AVG(effective_range_m)) AS avg_range_m
        FROM '{PROC_CELLS}'
        GROUP BY tech_tier
        ORDER BY tech_tier
    """).df()

    print(f"[OK] Procesare finalizata in {time.time() - start:.2f} secunde.")
    print(stats.to_string(index=False))


if __name__ == "__main__":
    process_opencellid()
