import geopandas as gpd
import pandas as pd
import numpy as np
import rasterio
from rasterstats import zonal_stats
from shapely.ops import unary_union
from shapely.geometry import Polygon
from src.config import (
    RAW_POPULATION,
    RAW_DEM,
    RAW_UAT,
    RAW_ROADS,
    PROC_CELLS,
    PROC_COVERAGE_4G,
    PROC_COVERAGE_5G,
    PROC_UAT_DESERTS,
    PROC_COVERED_ROADS,
    PROC_DEAD_ROADS,
    OUT_TOP_CSV,
    METRIC_CRS,
    WEB_CRS,
)


def compute_terrain_penalty(cells_gdf: gpd.GeoDataFrame) -> np.ndarray:
    if not RAW_DEM.exists() or len(cells_gdf) == 0:
        return np.ones(len(cells_gdf))

    buffers_2km = cells_gdf.geometry.buffer(2000)
    with rasterio.open(RAW_DEM) as src:
        buffers_dem_crs = buffers_2km.to_crs(src.crs)
        dem_nodata = src.nodata if src.nodata is not None else -9999

    stats = zonal_stats(buffers_dem_crs, str(RAW_DEM), stats=["std"], nodata=dem_nodata)
    std_elev = np.array([s["std"] if s["std"] is not None else 0.0 for s in stats])

    return np.clip(1.0 - (std_elev / 150.0) * 0.45, 0.55, 1.0)


def build_coverage_layer(df_tier: pd.DataFrame) -> gpd.GeoDataFrame:
    if len(df_tier) == 0:
        return gpd.GeoDataFrame(geometry=[Polygon()], crs=METRIC_CRS)

    gdf = gpd.GeoDataFrame(
        df_tier,
        geometry=gpd.points_from_xy(df_tier["lon"], df_tier["lat"]),
        crs=WEB_CRS,
    ).to_crs(METRIC_CRS)

    terrain_factor = compute_terrain_penalty(gdf)
    gdf["adjusted_range_m"] = gdf["effective_range_m"] * terrain_factor

    union_poly = unary_union(gdf.geometry.buffer(gdf["adjusted_range_m"])).simplify(50)
    return gpd.GeoDataFrame(geometry=[union_poly], crs=METRIC_CRS)


def compute_uncovered_pop(uat: gpd.GeoDataFrame, cov_gdf: gpd.GeoDataFrame, pop_nodata) -> pd.Series:
    if cov_gdf.is_empty.all():
        return uat["pop_total"].copy()

    uncovered = gpd.overlay(uat[["uat_code", "geometry"]], cov_gdf, how="difference")
    if len(uncovered) == 0:
        return pd.Series(0, index=uat.index)

    with rasterio.open(RAW_POPULATION) as src:
        uncovered_raster_crs = uncovered.to_crs(src.crs)
    stats = zonal_stats(uncovered_raster_crs, str(RAW_POPULATION), stats=["sum"], nodata=pop_nodata)
    uncovered["pop_uncov"] = [max(0, round(s["sum"] or 0)) for s in stats]
    grouped = uncovered.groupby("uat_code", as_index=False)["pop_uncov"].sum()
    merged = uat[["uat_code", "pop_total"]].merge(grouped, on="uat_code", how="left")
    return np.minimum(merged["pop_uncov"].fillna(0), merged["pop_total"])


def build_digital_deserts():
    df_cells = pd.read_parquet(PROC_CELLS)

    print("Calcul acoperire 4G (LTE)...")
    gdf_cov_4g = build_coverage_layer(df_cells[df_cells["tech_tier"] == "4G"].copy())

    print("Calcul acoperire 5G (NR)...")
    gdf_cov_5g = build_coverage_layer(df_cells[df_cells["tech_tier"] == "5G"].copy())

    uat = gpd.read_file(RAW_UAT).to_crs(METRIC_CRS)
    with rasterio.open(RAW_POPULATION) as src:
        uat_raster_crs = uat.to_crs(src.crs)
        pop_nodata = src.nodata if src.nodata is not None else -9999

    pop_stats = zonal_stats(uat_raster_crs, str(RAW_POPULATION), stats=["sum"], nodata=pop_nodata)
    uat["pop_total"] = [max(0, round(s["sum"] or 0)) for s in pop_stats]

    uat["pop_uncovered_4g"] = compute_uncovered_pop(uat, gdf_cov_4g, pop_nodata)
    uat["deficit_4g_pct"] = np.where(
        uat["pop_total"] > 0,
        np.round((uat["pop_uncovered_4g"] / uat["pop_total"]) * 100, 1),
        0.0,
    )

    uat["pop_uncovered_5g"] = compute_uncovered_pop(uat, gdf_cov_5g, pop_nodata)
    uat["deficit_5g_pct"] = np.where(
        uat["pop_total"] > 0,
        np.round((uat["pop_uncovered_5g"] / uat["pop_total"]) * 100, 1),
        0.0,
    )

    uat["digital_desert_score"] = np.round(
        uat["pop_uncovered_4g"] * (uat["deficit_4g_pct"] / 100.0), 1
    )

    print("Analiza retea rutiera (acoperita vs. zone moarte 4G)...")
    roads = gpd.read_file(RAW_ROADS).to_crs(METRIC_CRS)
    roads = roads[roads.geometry.geom_type.isin(["LineString", "MultiLineString"])].copy()
    roads = roads.dissolve(by="road_ref", as_index=False)
    roads["geometry"] = roads.geometry.simplify(25)

    covered_roads = gpd.overlay(roads, gdf_cov_4g, how="intersection")
    covered_roads = covered_roads[covered_roads.geometry.geom_type.isin(["LineString", "MultiLineString"])].copy()

    dead_roads = gpd.overlay(roads, gdf_cov_4g, how="difference")
    dead_roads = dead_roads[dead_roads.geometry.geom_type.isin(["LineString", "MultiLineString"])].copy()
    dead_roads = dead_roads.explode(index_parts=False).reset_index(drop=True)
    dead_roads["dead_km"] = np.round(dead_roads.geometry.length / 1000.0, 2)
    dead_roads = dead_roads[dead_roads["dead_km"] > 0.3]

    uat.to_crs(WEB_CRS).to_file(PROC_UAT_DESERTS, driver="GeoJSON")
    covered_roads.to_crs(WEB_CRS).to_file(PROC_COVERED_ROADS, driver="GeoJSON")
    dead_roads.to_crs(WEB_CRS).to_file(PROC_DEAD_ROADS, driver="GeoJSON")
    gdf_cov_4g.to_crs(WEB_CRS).to_file(PROC_COVERAGE_4G, driver="GeoJSON")
    gdf_cov_5g.to_crs(WEB_CRS).to_file(PROC_COVERAGE_5G, driver="GeoJSON")

    top_df = uat.sort_values("pop_uncovered_4g", ascending=False)[
        ["uat_code", "uat_name", "pop_total", "pop_uncovered_4g", "deficit_4g_pct", "deficit_5g_pct", "digital_desert_score"]
    ]
    top_df.to_csv(OUT_TOP_CSV, index=False)

    corabia = top_df[top_df["uat_name"].str.contains("Corabia", case=False, na=False)]
    if len(corabia) > 0:
        print("\n[Verificare Corabia]:")
        print(corabia.to_string(index=False))

    print("\n[OK] Top 10 Deserturi Digitale 4G:")
    print(top_df.head(10).to_string(index=False))


if __name__ == "__main__":
    build_digital_deserts()
