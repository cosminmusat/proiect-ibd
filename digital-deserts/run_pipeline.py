import subprocess
import sys
from src.config import PROCESSED_DIR, OUTPUT_DIR

STEPS = [
    ("Pasul 1/3: Filtrare Big Data OpenCelliD (DuckDB)", "src.01_ingest_bigdata"),
    ("Pasul 2/3: Modelare Spatiala, Relief & Populatie", "src.02_spatial_model"),
    ("Pasul 3/3: Generare Harta Interactiva (Folium)", "src.03_visualize_map"),
]


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for label, module_name in STEPS:
        print(f"\n=== {label} ===")
        subprocess.run([sys.executable, "-m", module_name], check=True)

    print("\n[FINALIZAT] Deschide output/harta_deserturi_digitale.html in browser.")


if __name__ == "__main__":
    main()
