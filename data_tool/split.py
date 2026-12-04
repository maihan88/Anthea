import random
import shutil
from collections import Counter
from pathlib import Path

from common import CLEAN_DIR, DATA, FLOWERS, REMOVED_DIR, SPLITS, print_table, read_manifest, write_manifest

SEED = 42
WEB_SPLIT_DIR = DATA / "web_split"
COMBINED_DIR = DATA / "combined"
MIN_WEB_IMAGES = 300


def sync_with_folders(rows):
    places = {"kept": CLEAN_DIR, "clip": REMOVED_DIR / "clip", "manual": REMOVED_DIR / "manual"}
    for row in rows:
        if row["source"] != "web" or row["status"] not in places:
            continue
        name = Path(row["filename"]).name
        row["status"] = "manual"
        row["filename"] = f"removed/manual/{row['flower']}/{name}"
        for status, folder in places.items():
            if (folder / row["flower"] / name).exists():
                row["status"] = status
                row["filename"] = (folder / row["flower"] / name).relative_to(DATA).as_posix()
                break
    return Counter(row["status"] for row in rows if row["source"] == "web")


def assign_splits(rows):
    for flower in FLOWERS:
        new_rows = []
        for row in rows:
            if row["source"] == "web" and row["flower"] == flower and row["status"] == "kept":
                if row["split"] not in SPLITS:
                    new_rows.append(row)

        new_rows.sort(key=lambda row: row["filename"])
        random.Random(SEED).shuffle(new_rows)
        n_train = round(len(new_rows) * 0.70)
        n_val = round(len(new_rows) * 0.15)
        for i in range(len(new_rows)):
            if i < n_train:
                new_rows[i]["split"] = "train"
            elif i < n_train + n_val:
                new_rows[i]["split"] = "val"
            else:
                new_rows[i]["split"] = "test"

    for row in rows:
        if row["status"] != "kept":
            row["split"] = ""


def copy_files(rows):
    for folder in (WEB_SPLIT_DIR, COMBINED_DIR):
        if folder.exists():
            shutil.rmtree(folder)

    for row in rows:
        if row["status"] != "kept":
            continue
        targets = []
        if row["source"] == "web":
            targets.append(WEB_SPLIT_DIR / row["split"] / row["flower"])
        if row["split"] in ("train", "val"):
            targets.append(COMBINED_DIR / row["split"] / row["flower"])

        source = DATA / row["filename"]
        for folder in targets:
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, folder / source.name)


def make_zips():
    shutil.make_archive(str(DATA / "combined"), "zip", root_dir=DATA, base_dir="combined")
    shutil.make_archive(str(DATA / "web_test"), "zip", root_dir=DATA, base_dir="web_split/test")


if __name__ == "__main__":
    rows = read_manifest()
    web_kept = [row for row in rows if row["source"] == "web" and row["status"] == "kept"]
    if not web_kept:
        raise SystemExit("manifest.csv chưa có ảnh web: chạy crawl.py rồi clean.py trước.")

    status_counts = sync_with_folders(rows)
    print(f"Ảnh web: giữ {status_counts['kept']}, CLIP loại {status_counts['clip']}, bỏ tay {status_counts['manual']}")
    assign_splits(rows)
    print("Đang chép ảnh vào data/web_split/ và data/combined/…")
    copy_files(rows)
    print("Đang nén data/combined.zip và data/web_test.zip…")
    make_zips()
    write_manifest(rows)

    web = Counter((row["flower"], row["split"]) for row in rows if row["source"] == "web" and row["status"] == "kept")
    print_table("Ảnh web đã chia (data/web_split):", web, SPLITS)
    combined = Counter((row["flower"], row["split"]) for row in rows
                       if row["status"] == "kept" and row["split"] in ("train", "val"))
    print_table("TF Flowers + web (data/combined):", combined, ["train", "val"])

    for flower in FLOWERS:
        total = sum(web[(flower, split)] for split in SPLITS)
        if total < MIN_WEB_IMAGES:
            print(f"Cảnh báo: {flower} mới có {total} ảnh web, dưới {MIN_WEB_IMAGES}. Thêm từ khóa rồi chạy lại crawl.py, clean.py.")

    print("\nTiếp theo: đưa data/combined.zip và data/web_test.zip lên Drive.")
