"""Plant ID photos from iNaturalist for plants with little labelled data (oats, canola, house plants).

    python ml/src/fetch_inaturalist.py --out data            # every taxon in configs/inaturalist.json
    python ml/src/fetch_inaturalist.py --out data --only oats canola

Photos go to data/<folder>/inat_<observation id>.jpg (one photo per observation, medium size, CC licences only).
They only teach the plant head: their health is unknown. The public API asks for about one request per second,
so this takes a few minutes. Look through some photos before training: community IDs can be wrong.
"""
import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import labels as L

API = "https://api.inaturalist.org/v1"
LICENCES = "cc0,cc-by,cc-by-sa,cc-by-nc,cc-by-nc-sa"


def get(path: str, **params):
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "cropdisease-capstone-ml", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode())
    time.sleep(1.0)
    return data


def taxon_id(name: str) -> int:
    results = get("taxa", q=name, is_active="true", per_page=10)["results"]
    exact = [t for t in results if t["name"].lower() == name.lower()]
    if not (exact or results):
        raise SystemExit(f"iNaturalist has no taxon called {name!r}")
    return (exact or results)[0]["id"]


def fetch(taxon: str, folder: str, n: int, out: Path) -> int:
    tid = taxon_id(taxon)
    dst = out / folder
    dst.mkdir(parents=True, exist_ok=True)
    have, last_id = 0, None
    while have < n:
        params = dict(taxon_id=tid, photos="true", photo_license=LICENCES, per_page=200, order_by="id",
                      order="desc", quality_grade="research,needs_id,casual")
        if last_id:
            params["id_below"] = last_id
        obs = get("observations", **params)["results"]
        if not obs:
            break
        for o in obs:
            last_id = o["id"]
            photo = next((p for p in o.get("photos", []) if p.get("license_code")), None)
            if photo is None:
                continue
            path = dst / f"inat_{o['id']}.jpg"
            if not path.exists():
                url = photo["url"].replace("/square.", "/medium.")
                try:
                    with urllib.request.urlopen(url, timeout=60) as r:
                        path.write_bytes(r.read())
                except Exception as err:
                    print(f"    skipped observation {o['id']}: {err}")
                    continue
            have += 1
            if have >= n:
                break
    return have


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("data"))
    ap.add_argument("--only", nargs="+", default=None, help="data folders to fetch, e.g. oats canola")
    args = ap.parse_args()
    raw = L.load_raw()
    cfg = json.loads((L.ROOT / "configs/inaturalist.json").read_text())
    for t in cfg["taxa"]:
        if args.only and t["folder"] not in args.only:
            continue
        if L.targets_for(t["folder"], raw) is None:
            raise SystemExit(f"{t['folder']} is not a data folder of ours")
        n = fetch(t["taxon"], t["folder"], t["max"], args.out)
        print(f"{t['folder']:20s} <- {t['taxon']:28s} {n:5d} photos", flush=True)


if __name__ == "__main__":
    main()
