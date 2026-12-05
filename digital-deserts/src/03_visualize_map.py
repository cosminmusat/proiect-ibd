import folium
import geopandas as gpd
from src.config import (
    PROC_UAT_DESERTS,
    PROC_COVERED_ROADS,
    PROC_DEAD_ROADS,
    PROC_COVERAGE_4G,
    PROC_COVERAGE_5G,
    OUT_MAP_HTML,
)


def create_interactive_map():
    uat = gpd.read_file(PROC_UAT_DESERTS)
    covered_roads = gpd.read_file(PROC_COVERED_ROADS)
    dead_roads = gpd.read_file(PROC_DEAD_ROADS)
    cov_4g = gpd.read_file(PROC_COVERAGE_4G)
    cov_5g = gpd.read_file(PROC_COVERAGE_5G)

    m = folium.Map(
        location=[45.9432, 24.9668],
        zoom_start=7,
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        attr="Esri Dark Gray",
        name="Harta Intunecata (Esri Dark)",
    )

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Esri Street Map",
        name="Harta Rutiera Luminoasa (Esri Streets)",
    ).add_to(m)

    folium.Choropleth(
        geo_data=uat,
        name="Deficit Acoperire 4G (% Populatie)",
        data=uat,
        columns=["uat_code", "deficit_4g_pct"],
        key_on="feature.properties.uat_code",
        fill_color="YlOrRd",
        fill_opacity=0.60,
        line_opacity=0.25,
        legend_name="Procent Populatie fara Semnal 4G (%)",
    ).add_to(m)

    folium.GeoJson(
        cov_4g,
        name="Acoperire 4G (LTE)",
        style_function=lambda _: {
            "fillColor": "#00d4ff",
            "color": "#00d4ff",
            "weight": 0.6,
            "fillOpacity": 0.20,
        },
        show=False,
    ).add_to(m)

    folium.GeoJson(
        cov_5g,
        name="Acoperire 5G (NR)",
        style_function=lambda _: {
            "fillColor": "#b84dff",
            "color": "#b84dff",
            "weight": 0.8,
            "fillOpacity": 0.30,
        },
        show=True,
    ).add_to(m)

    if len(covered_roads) > 0:
        folium.GeoJson(
            covered_roads,
            name="Drumuri Principale cu Semnal 4G",
            style_function=lambda _: {"color": "#2ecc71", "weight": 2.0, "opacity": 0.75},
            show=True,
        ).add_to(m)

    if len(dead_roads) > 0:
        folium.GeoJson(
            dead_roads,
            name="Drumuri Principale fara Semnal 4G (Zone Moarte)",
            style_function=lambda _: {"color": "#ff2a55", "weight": 3.5, "opacity": 0.95},
            tooltip=folium.GeoJsonTooltip(
                fields=["road_ref", "dead_km"],
                aliases=["Drum:", "Segment fara semnal 4G (km):"],
                localize=True,
            ),
            show=True,
        ).add_to(m)

    folium.GeoJson(
        uat,
        name="Detalii Localitati (UAT)",
        style_function=lambda _: {"fillOpacity": 0, "weight": 0},
        tooltip=folium.GeoJsonTooltip(
            fields=["uat_name", "pop_total", "deficit_4g_pct", "pop_uncovered_4g", "deficit_5g_pct"],
            aliases=[
                "Localitate:",
                "Populatie totala:",
                "Deficit 4G (%):",
                "Populatie fara 4G:",
                "Deficit 5G (%):",
            ],
            localize=True,
        ),
    ).add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)

    OUT_MAP_HTML.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(OUT_MAP_HTML))
    print(f"[OK] Harta salvata in: {OUT_MAP_HTML}")


if __name__ == "__main__":
    create_interactive_map()
