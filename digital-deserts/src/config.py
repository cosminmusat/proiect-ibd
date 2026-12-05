from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
OUTPUT_DIR = BASE_DIR / "output"

RAW_CELLS = RAW_DIR / "cell_towers.csv.gz"
RAW_POPULATION = RAW_DIR / "worldpop_rou.tif"
RAW_DEM = RAW_DIR / "dem_rou.tif"
RAW_UAT = RAW_DIR / "uat_rou.geojson"
RAW_ROADS = RAW_DIR / "roads_rou.geojson"

PROC_CELLS = PROCESSED_DIR / "romania_cells.parquet"
PROC_COVERAGE_4G = PROCESSED_DIR / "coverage_4g.geojson"
PROC_COVERAGE_5G = PROCESSED_DIR / "coverage_5g.geojson"
PROC_UAT_DESERTS = PROCESSED_DIR / "uat_deserts.geojson"
PROC_COVERED_ROADS = PROCESSED_DIR / "covered_roads_4g.geojson"
PROC_DEAD_ROADS = PROCESSED_DIR / "dead_roads_4g.geojson"

OUT_MAP_HTML = OUTPUT_DIR / "harta_deserturi_digitale.html"
OUT_TOP_CSV = OUTPUT_DIR / "top_deserturi_digitale.csv"

MCC_ROMANIA = 226
METRIC_CRS = "EPSG:3844"
WEB_CRS = "EPSG:4326"
MAX_CELL_RANGE_M = 15000
