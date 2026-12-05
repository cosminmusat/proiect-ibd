import os
import io
import requests
import geopandas as gpd
import rasterio
from rasterio.merge import merge
from src.config import RAW_DIR, RAW_CELLS, RAW_POPULATION, RAW_DEM, RAW_UAT, RAW_ROADS, WEB_CRS

OPENCELLID_TOKEN = os.getenv("OPENCELLID_TOKEN", "").strip()
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) DigitalDeserts/1.0"}
RAW_DIR.mkdir(parents=True, exist_ok=True)


def is_valid_file(path, min_bytes=1024):
    return path.exists() and path.stat().st_size >= min_bytes


def download_stream(url, dest_path, check_gzip=False):
    tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")
    with requests.get(url, headers=HEADERS, stream=True, timeout=120) as r:
        r.raise_for_status()
        chunks = r.iter_content(chunk_size=16384)
        first_chunk = next(chunks, b"")
        if not first_chunk:
            raise RuntimeError(f"Raspuns gol de la {url}")
        if check_gzip and not first_chunk.startswith(b"\x1f\x8b"):
            msg = first_chunk[:300].decode("utf-8", errors="ignore")
            raise RuntimeError(f"OpenCelliD eroare: {msg}")
        with open(tmp_path, "wb") as f:
            f.write(first_chunk)
            for chunk in chunks:
                f.write(chunk)
    tmp_path.replace(dest_path)


def fetch_uat():
    if is_valid_file(RAW_UAT, 50_000):
        print(f"[1/5] UAT Romania deja prezent ({RAW_UAT.stat().st_size // 1024} KB).")
        return
    meta = requests.get("https://www.geoboundaries.org/api/current/gbOpen/ROU/ADM2/", headers=HEADERS, timeout=30).json()
    gj_url = meta.get("simplifiedGeometryGeoJSON", meta["gjDownloadURL"])
    tmp_gj = RAW_DIR / "tmp_gb.geojson"
    download_stream(gj_url, tmp_gj)
    uat = gpd.read_file(tmp_gj)
    tmp_gj.unlink(missing_ok=True)
    uat["uat_code"] = uat["shapeID"]
    uat["uat_name"] = uat["shapeName"]
    uat[["uat_code", "uat_name", "geometry"]].to_file(RAW_UAT, driver="GeoJSON")


def fetch_population():
    if is_valid_file(RAW_POPULATION, 100_000):
        print(f"[2/5] WorldPop Romania deja prezent ({RAW_POPULATION.stat().st_size // 1024} KB).")
        return
    wp_url = "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km_UNadj/2020/ROU/rou_ppp_2020_1km_Aggregated_UNadj.tif"
    download_stream(wp_url, RAW_POPULATION)


def fetch_dem():
    if is_valid_file(RAW_DEM, 100_000):
        print(f"[3/5] Relief DEM Romania deja prezent ({RAW_DEM.stat().st_size // 1024} KB).")
        return
    datasets = []
    for x in range(71, 75):
        for y in range(44, 47):
            tile_url = f"https://s3.amazonaws.com/elevation-tiles-prod/geotiff/7/{x}/{y}.tif"
            resp = requests.get(tile_url, headers=HEADERS, timeout=30)
            if resp.status_code == 200:
                datasets.append(rasterio.open(io.BytesIO(resp.content)))
    mosaic, out_trans = merge(datasets)
    out_meta = datasets[0].meta.copy()
    out_meta.update({"driver": "GTiff", "height": mosaic.shape[1], "width": mosaic.shape[2], "transform": out_trans, "compress": "lzw"})
    with rasterio.open(RAW_DEM, "w", **out_meta) as dest:
        dest.write(mosaic)
    for ds in datasets:
        ds.close()


def fetch_roads():
    if is_valid_file(RAW_ROADS, 20_000):
        print(f"[4/5] Drumuri Romania deja prezente ({RAW_ROADS.stat().st_size // 1024} KB).")
        return
    print("[4/5] Restaurare retea rutiera (Natural Earth)...")
    tmp_ne = RAW_DIR / "tmp_ne_roads.geojson"
    ne_url = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_roads.geojson"
    download_stream(ne_url, tmp_ne)
    ne = gpd.read_file(tmp_ne)
    tmp_ne.unlink(missing_ok=True)
    ne = ne.cx[20.2:29.7, 43.6:48.3].copy()
    ref_series = None
    for col in ["name", "label", "type"]:
        if col in ne.columns:
            ref_series = ne[col] if ref_series is None else ref_series.fillna(ne[col])
    ne["road_ref"] = (ref_series.fillna("DN") if ref_series is not None else "DN").astype(str)
    roads_gdf = ne[["road_ref", "geometry"]].set_crs(WEB_CRS, allow_override=True)

    uat = gpd.read_file(RAW_UAT)
    roads_ro = gpd.clip(roads_gdf, uat.union_all())
    roads_ro = roads_ro[~roads_ro.is_empty].copy()
    roads_ro.to_file(RAW_ROADS, driver="GeoJSON")
    print(f"      -> Salvat {len(roads_ro)} segmente de drum.")


def fetch_cells():
    if is_valid_file(RAW_CELLS, 100_000):
        print(f"[5/5] OpenCelliD Romania deja prezent ({RAW_CELLS.stat().st_size // 1024} KB).")
        return
    if not OPENCELLID_TOKEN:
        raise RuntimeError("Lipseste OPENCELLID_TOKEN!")
    oc_url = f"https://opencellid.org/ocid/downloads?token={OPENCELLID_TOKEN}&type=mcc&file=226.csv.gz"
    download_stream(oc_url, RAW_CELLS, check_gzip=True)


def main():
    fetch_uat()
    fetch_population()
    fetch_dem()
    fetch_roads()
    fetch_cells()
    print("\n[OK] Toate cele 5 seturi de date sunt pregatite.")


if __name__ == "__main__":
    main()
