import csv
import re
import unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
TF_DIR = DATA / "tf_flowers_split"
RAW_DIR = DATA / "raw"
CRAWL_LOG = DATA / "crawl_log.csv"
CLEAN_DIR = DATA / "clean"
REMOVED_DIR = DATA / "removed"
MANIFEST = BASE / "data_tool" / "manifest.csv"

SPLITS = ["train", "val", "test"]
FLOWERS = ["daisy", "dandelion", "roses", "sunflowers", "tulips"]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}

COLUMNS = ["filename", "flower", "source", "keyword", "width", "height", "phash", "status", "split", "raw_file"]


def read_manifest():
    if not MANIFEST.exists():
        return []
    with open(MANIFEST, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_manifest(rows):
    with open(MANIFEST, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def folder_name(keyword):
    text = keyword.lower().replace("đ", "d")
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


def list_images(folder):
    return sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in IMAGE_EXTS)


def print_table(title, counts, columns):
    print(f"\n{title}")
    print(f"{'loài':12}" + "".join(f"{c:>11}" for c in columns) + f"{'tổng':>8}")
    for flower in FLOWERS:
        values = [counts.get((flower, c), 0) for c in columns]
        print(f"{flower:12}" + "".join(f"{v:>11}" for v in values) + f"{sum(values):>8}")
    totals = [sum(counts.get((f, c), 0) for f in FLOWERS) for c in columns]
    print(f"{'tổng':12}" + "".join(f"{v:>11}" for v in totals) + f"{sum(totals):>8}")
