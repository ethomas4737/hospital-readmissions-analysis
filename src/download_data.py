"""
Download the CMS Provider Data Catalog files this project uses.

The public CSV URLs carry a version hash + timestamp that changes every time CMS
refreshes the catalog, so hard-coding them rots. Instead we ask the metastore API
for the dataset's *current* distribution and download whatever it points at.

    python src/download_data.py
    python src/download_data.py --out data/raw

Datasets:
    9n3s-kdb3  Hospital Readmissions Reduction Program
    xubh-q36u  Hospital General Information
    632h-zaca  Unplanned Hospital Visits - Hospital
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests

METASTORE = (
    "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/{id}"
    "?show-reference-ids"
)

DATASETS = {
    "9n3s-kdb3": "hrrp.csv",                    # Hospital Readmissions Reduction Program
    "xubh-q36u": "hospital_general_info.csv",   # Hospital General Information
    "632h-zaca": "unplanned_hospital_visits.csv",
}

TIMEOUT = 60


def resolve_csv_url(dataset_id: str) -> str:
    """Return the current CSV downloadURL for a Provider Data Catalog dataset."""
    meta = requests.get(METASTORE.format(id=dataset_id), timeout=TIMEOUT)
    meta.raise_for_status()
    body = meta.json()

    # distribution can be a list of dicts (with show-reference-ids) or of URLs
    for dist in body.get("distribution", []):
        data = dist.get("data", dist) if isinstance(dist, dict) else {}
        url = data.get("downloadURL")
        fmt = (data.get("format") or data.get("mediaType") or "").lower()
        if url and ("csv" in fmt or url.lower().endswith(".csv")):
            return url
    raise RuntimeError(f"No CSV distribution found for dataset {dataset_id}")


def download(url: str, dest: Path) -> None:
    with requests.get(url, stream=True, timeout=TIMEOUT) as r:
        r.raise_for_status()
        dest.write_bytes(r.content)
    print(f"  saved {dest}  ({dest.stat().st_size / 1_000_000:.1f} MB)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="data/raw", help="output directory")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    for dataset_id, filename in DATASETS.items():
        print(f"{dataset_id} -> {filename}")
        try:
            url = resolve_csv_url(dataset_id)
            print(f"  resolved {url}")
            download(url, out / filename)
        except Exception as exc:  # noqa: BLE001 - surface any failure, keep going
            print(f"  FAILED: {exc}", file=sys.stderr)

    print("\nDone. Next: python src/clean.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
