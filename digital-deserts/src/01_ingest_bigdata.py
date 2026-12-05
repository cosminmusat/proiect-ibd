import time
import resource
import duckdb
from src.config import RAW_CELLS, PROC_CELLS, OUTPUT_DIR, MCC_ROMANIA, MAX_CELL_RANGE_M


def process_opencellid():
    start = time.time()
    PROC_CELLS.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    compressed_gb = RAW_CELLS.stat().st_size / (1024 ** 3)
    print(f"Fisier intrare: {RAW_CELLS.name} ({compressed_gb:.2f} GB comprimat GZIP)")

    con = duckdb.connect()

    csv_source = f"""
        read_csv(
            '{RAW_CELLS}',
            delim=',',
            compression='gzip',
            header=false,
            names=['radio', 'mcc', 'net', 'area', 'cell', 'unit', 'lon', 'lat', 'range', 'samples', 'changeable', 'created', 'updated', 'averageSignal'],
            types={{'radio': 'VARCHAR', 'mcc': 'VARCHAR', 'net': 'VARCHAR', 'area': 'VARCHAR', 'cell': 'VARCHAR', 'unit': 'VARCHAR', 'lon': 'DOUBLE', 'lat': 'DOUBLE', 'range': 'DOUBLE', 'samples': 'INTEGER'}},
            ignore_errors=true
        )
    """

    global_stats_path = OUTPUT_DIR / "global_telecom_stats.csv"
    global_df = con.execute(f"""
        SELECT
            radio AS technology,
            COUNT(*) AS total_cells_global,
            COUNT(DISTINCT try_cast(mcc AS INTEGER)) AS countries_count,
            ROUND(AVG(range)) AS avg_range_m,
            SUM(samples) AS total_measurements
        FROM {csv_source}
        WHERE try_cast(mcc AS INTEGER) IS NOT NULL
        GROUP BY radio
        ORDER BY total_cells_global DESC
    """).df()
    global_df.to_csv(global_stats_path, index=False)
    total_global_rows = int(global_df["total_cells_global"].sum())

    con.execute(f"""
    COPY (
        SELECT
            CASE
                WHEN radio = 'LTE' THEN '4G'
                ELSE '2G_3G'
            END AS tech_tier,
            ROUND(lon, 4) AS lon,
            ROUND(lat, 4) AS lat,
            MAX(
                LEAST(
                    CASE
                        WHEN radio = 'LTE' AND range <= 1000 THEN 4500
                        ELSE GREATEST(range, 1500)
                    END,
                    {MAX_CELL_RANGE_M}
                )
            ) AS effective_range_m,
            SUM(samples) AS total_samples,
            COUNT(*) AS sector_count
        FROM {csv_source}
        WHERE try_cast(mcc AS INTEGER) = {MCC_ROMANIA}
          AND samples >= 1
          AND lon BETWEEN 20.0 AND 30.0
          AND lat BETWEEN 43.5 AND 48.5
        GROUP BY tech_tier, ROUND(lon, 4), ROUND(lat, 4)
    ) TO '{PROC_CELLS}' (FORMAT PARQUET, COMPRESSION 'ZSTD');
    """)

    ro_stats = con.execute(f"""
        SELECT
            tech_tier,
            SUM(sector_count) AS raw_cells,
            COUNT(*) AS unique_towers,
            ROUND(AVG(effective_range_m)) AS avg_range_m
        FROM '{PROC_CELLS}'
        GROUP BY tech_tier
        ORDER BY tech_tier
    """).df()

    elapsed = time.time() - start
    peak_ram_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    rows_per_sec = total_global_rows / elapsed if elapsed > 0 else 0

    print("\n=== METRICI BIG DATA (INGESTIE GLOBALA) ===")
    print(f"Total inregistrari procesate global : {total_global_rows:,} randuri")
    print(f"Timp total de procesare            : {elapsed:.2f} secunde")
    print(f"Viteza de procesare (Throughput)   : {rows_per_sec:,.0f} randuri/secunda")
    print(f"Varf consum memorie RAM (Peak RSS) : {peak_ram_mb:.1f} MB")

    print("\n--- Rezumat Celule Extrase pentru Romania (MCC 226) ---")
    print(ro_stats.to_string(index=False))


if __name__ == "__main__":
    process_opencellid()
