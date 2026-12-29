"""Builds backend/app/data/fsa_centroids.json: the centre of every Ontario postal area (first 3 characters).

The outbreak map uses these centres to place alerts. Only the postal area is used, never an address.

1. Download https://download.geonames.org/export/zip/CA.zip (free, CC BY 4.0; Canada is listed by
   postal area, which is exactly what we need) and unzip it. You get CA.txt.
2. From the repo root run:  python scripts/build_fsa_centroids.py path/to/CA.txt
3. Commit the updated backend/app/data/fsa_centroids.json.
"""
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "backend" / "app" / "data" / "fsa_centroids.json"
ONTARIO_LETTERS = "KLMNP"


def main(path: str) -> None:
    centroids: dict[str, list[float]] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if len(cols) < 11:
            continue
        fsa = cols[1].strip().upper()[:3]
        if len(fsa) != 3 or fsa[0] not in ONTARIO_LETTERS:
            continue
        try:
            lat, lng = float(cols[9]), float(cols[10])
        except ValueError:
            continue
        centroids.setdefault(fsa, [round(lat, 4), round(lng, 4)])
    if not centroids:
        sys.exit("No Ontario postal areas found. Is this the CA.txt file from GeoNames?")
    OUT.write_text(json.dumps({
        "source": "GeoNames postal code data (https://www.geonames.org), postal-area centres for Ontario.",
        "attribution": "Postal areas: GeoNames (CC BY 4.0)",
        "centroids": dict(sorted(centroids.items())),
    }, indent=2) + "\n")
    print(f"Wrote {len(centroids)} Ontario postal areas to {OUT}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/build_fsa_centroids.py path/to/CA.txt")
    main(sys.argv[1])
