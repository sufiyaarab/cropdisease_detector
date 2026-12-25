"""Download folder-style image datasets (Zenodo, Mendeley Data, Kaggle) and add them to data/<folder>/*.jpg.

Datasets and their class mappings are in ml/configs/folder_datasets.json (wheat, barley, soybean, corn,
snake plant and other house plants). Each photo is shrunk (longest side 512 px) and saved as
data/<folder>/<tag>_<id>.jpg, so the tag shows up as its own source in metrics.json.

    python ml/src/prepare_folder_datasets.py --raw raw --download --list      # fetch, then show class folders
    python ml/src/prepare_folder_datasets.py --raw raw --out data             # add the photos
    python ml/src/prepare_folder_datasets.py --raw raw --out data --only jicwheat barleyet

Zips are read in place (not extracted), so a big dataset needs its download size on disk, not twice that.
.rar files are unpacked once next to the .rar (needs unrar or 7z; Colab: apt-get install unrar).
Datasets without class folders (the class is in the file name, e.g. BrownRust1018.png): "label_from": "filename".
Kaggle downloads need KAGGLE_USERNAME / KAGGLE_KEY in the environment (the Colab notebook asks for them).
A "manual" dataset: download it yourself and put the folder or zip in <raw>/<tag>/.
"""
import argparse
import fnmatch
import hashlib
import io
import json
import re
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image

import labels as L

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
MAX_SIDE = 512
CHUNK = 1 << 20


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


# ---------- download ----------
def _get_json(url: str):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "cropdisease-ml"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def _download(url: str, dst: Path) -> None:
    if dst.exists() and dst.stat().st_size > 0:
        print(f"    have {dst.name}")
        return
    print(f"    downloading {dst.name} ...", flush=True)
    tmp = dst.with_suffix(dst.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "cropdisease-ml"})
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        while chunk := r.read(CHUNK):
            f.write(chunk)
    tmp.rename(dst)


def wanted(name: str, patterns) -> bool:
    return not patterns or any(fnmatch.fnmatch(name, p) for p in patterns)


def mendeley_files(f: dict):
    """Yield (folder path, file) for a Mendeley dataset: the files at the top, then those inside its folders."""
    base = f"https://data.mendeley.com/public-api/datasets/{f['id']}"

    def files_in(folder_id):
        return _get_json(f"{base}/files?folder_id={folder_id}&version={f['version']}")

    if not f.get("folders"):
        for item in files_in("root"):
            yield Path(), item
    folders = {d["id"]: d for d in _get_json(f"{base}/folders/{f['version']}")}
    for d in folders.values():
        names, up = [d["name"]], d.get("parent_id")
        while up in folders:
            names.insert(0, folders[up]["name"])
            up = folders[up].get("parent_id")
        if f.get("folders") and names[0] not in f["folders"]:
            continue
        for item in files_in(d["id"]):
            yield Path(*[n.replace("/", "_") for n in names]), item


def fetch(entry: dict, dest: Path) -> None:
    f = entry["fetch"]
    dest.mkdir(parents=True, exist_ok=True)
    kind = f["type"]
    if kind == "zenodo":
        rec = _get_json(f"https://zenodo.org/api/records/{f['record']}")
        for item in rec["files"]:
            if wanted(item["key"], f.get("files")):
                _download(item["links"]["self"], dest / item["key"])
    elif kind == "mendeley":
        found = 0
        for sub, item in mendeley_files(f):
            if wanted(item["filename"], f.get("files")):
                folder = dest / sub
                folder.mkdir(parents=True, exist_ok=True)
                _download(item["content_details"]["download_url"], folder / item["filename"])
                found += 1
        if not found:
            print(f"    Mendeley listed no matching files. Use 'Download All' on the dataset page and put the zip in {dest}")
    elif kind == "kaggle":
        if not any(dest.iterdir()):
            subprocess.run(["kaggle", "datasets", "download", "-d", f["slug"], "-p", str(dest)], check=True)
    elif kind == "manual":
        if not any(dest.iterdir()):
            print(f"    {entry['tag']}: download it yourself from {f['url']} and put it in {dest}")
    else:
        raise SystemExit(f"{entry['tag']}: unknown fetch type {kind}")


# ---------- reading ----------
def images(root: Path):
    """Yield (path_parts, opener) for every image under root, looking inside zip files too."""
    for p in sorted(root.rglob("*")):
        if p.suffix.lower() in IMG_EXT and p.is_file():
            rel = p.relative_to(root).parts
            yield rel, (lambda p=p: p.read_bytes())
        elif p.suffix.lower() == ".zip":
            try:
                z = zipfile.ZipFile(p)
            except zipfile.BadZipFile:
                print(f"    WARNING: {p.name} is not a valid zip, skipped")
                continue
            for info in z.infolist():
                if not info.is_dir() and Path(info.filename).suffix.lower() in IMG_EXT:
                    parts = (p.stem, *Path(info.filename).parts)
                    yield parts, (lambda z=z, info=info: z.read(info))
        elif p.suffix.lower() == ".rar" and not (p.parent / f".{p.stem}.unpacked").exists():
            print(f"    WARNING: {p.name} is not unpacked (install unrar: !apt-get -qq install unrar), skipped")


def class_of(parts, entry):
    """Our data folder for an image path, from the deepest folder whose name matches class_map."""
    cmap = {norm(k): v for k, v in entry["class_map"].items()}
    contains = entry.get("match") == "contains"
    comps = list(reversed(parts[:-1]))
    if entry.get("label_from") == "filename":  # BrownRust1018.png -> "brownrust" is checked first
        comps.insert(0, re.sub(r"[0-9]+", "", Path(parts[-1]).stem))
    for comp in comps:
        n = norm(comp)
        if not contains:
            if n in cmap:
                return cmap[n], comp
            continue
        hits = [k for k in cmap if k in n]
        if hits:
            return cmap[max(hits, key=len)], comp  # longest key wins: "rattlesnake" before "snakeplant"
    return entry.get("default"), (parts[-2] if len(parts) > 1 else "")


def keep(parts, entry) -> bool:
    path = "/".join(parts).lower()
    if entry.get("include") and not any(s.lower() in path for s in entry["include"]):
        return False
    return not any(s.lower() in path for s in entry.get("exclude", []))


def unpack_rars(root: Path) -> None:
    """Unpack every .rar under root once, into a folder next to it (a hidden marker file remembers it's done)."""
    for rar in sorted(root.rglob("*.rar")):
        marker = rar.parent / f".{rar.stem}.unpacked"
        if marker.exists():
            continue
        out = rar.parent / rar.stem
        out.mkdir(exist_ok=True)
        if shutil.which("unrar"):
            cmd = ["unrar", "x", "-o+", "-inul", str(rar), str(out) + "/"]
        elif shutil.which("7z"):
            cmd = ["7z", "x", "-y", "-bd", f"-o{out}", str(rar)]
        else:
            print(f"    {rar.name}: no unrar or 7z here (Colab: !apt-get -qq install unrar), skipped")
            continue
        print(f"    unpacking {rar.name} ...", flush=True)
        if subprocess.run(cmd, stdout=subprocess.DEVNULL).returncode == 0:
            marker.touch()
        else:
            print(f"    WARNING: unpacking {rar.name} failed (incomplete download?)")


def plan(entry: dict, root: Path):
    """{data folder: [(sort key, parts, opener)]} and {class folder seen: data folder}."""
    by_label, seen = {}, {}
    for parts, opener in images(root):
        if not keep(parts, entry):
            continue
        label, comp = class_of(parts, entry)
        seen[comp] = label
        if label:
            key = hashlib.md5("/".join(parts).encode()).hexdigest()
            by_label.setdefault(label, []).append((key, parts, opener))
    return by_label, seen


def save(data: bytes, dst: Path) -> bool:
    try:
        img = Image.open(io.BytesIO(data))
        img = img.convert("RGB")
    except Exception:
        return False
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst, quality=92)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=Path("raw"), help="downloads go to <raw>/<tag>/")
    ap.add_argument("--out", type=Path, default=Path("data"))
    ap.add_argument("--config", type=Path, default=L.ROOT / "configs/folder_datasets.json")
    ap.add_argument("--only", nargs="+", default=None, help="tags to use (default: every enabled dataset)")
    ap.add_argument("--download", action="store_true", help="fetch missing files first")
    ap.add_argument("--list", action="store_true", help="only show class folders and where they would go")
    args = ap.parse_args()

    raw = L.load_raw()
    valid = L.valid_folders(raw)
    entries = json.loads(args.config.read_text())["datasets"]
    entries = [e for e in entries if (e["tag"] in args.only if args.only else e.get("enabled"))]
    for e in entries:
        assert re.fullmatch(r"[a-z0-9]+", e["tag"]), f"tag {e['tag']!r}: lower-case letters and digits only"
        bad = {v for v in [*e["class_map"].values(), e.get("default")] if v and v not in valid}
        if bad:
            raise SystemExit(f"{e['tag']}: class_map uses folders that aren't ours: {sorted(bad)}")

    for e in entries:
        root = args.raw / e["tag"]
        print(f"\n== {e['tag']}: {e['name']}")
        if args.download:
            try:
                fetch(e, root)
            except Exception as err:  # network / API problems: say what to do instead of a traceback
                print(f"    download failed ({err}). Download it in a browser and put the files in {root}/")
                continue
        if not root.exists() or not any(root.iterdir()):
            print(f"    nothing in {root}/, skipped")
            continue
        unpack_rars(root)
        by_label, seen = plan(e, root)
        if args.list:
            for comp, label in sorted(seen.items()):
                print(f"    {comp!r:55s} -> {label or '(skipped)'}")
            continue
        cap = e.get("max_per_class")
        for label, items in sorted(by_label.items()):
            items.sort(key=lambda t: t[0])  # same pick every run
            n = 0
            for key, _parts, opener in items:
                if cap and n >= cap:
                    break
                n += save(opener(), args.out / label / f"{e['tag']}_{key[:16]}.jpg")
            print(f"    {label:32s} {n:5d} of {len(items)}")


if __name__ == "__main__":
    main()
