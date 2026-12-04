import csv
import shutil
from collections import Counter

import imagehash
from PIL import Image, ImageOps

from common import (CLEAN_DIR, CRAWL_LOG, DATA, FLOWERS, RAW_DIR, REMOVED_DIR, folder_name, list_images,
                    print_table, read_manifest, write_manifest)

MIN_SIDE = 100
MAX_SIDE = 800
MAX_DISTANCE = 5
STATUSES = ["kept", "corrupt", "small", "duplicate", "leak"]


def open_image(path):
    try:
        with Image.open(path) as img:
            img.verify()
        img = Image.open(path)
        img.load()
        return img
    except Exception:
        return None


def normalize(img):
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        white = Image.new("RGB", img.size, "white")
        white.paste(img, mask=img.getchannel("A"))
        img = white
    else:
        img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    return img


def read_keyword_names():
    with open(CRAWL_LOG, encoding="utf-8-sig", newline="") as f:
        return {(row["flower"], folder_name(row["keyword"])): row["keyword"] for row in csv.DictReader(f)}


def is_similar(hash_value, hash_list):
    return any((hash_value ^ other).bit_count() <= MAX_DISTANCE for other in hash_list)


def check(path, kept_hashes, test_val_hashes):
    img = open_image(path)
    if img is None:
        return "corrupt", None, ("", ""), ""
    size = img.size
    if min(size) < MIN_SIDE:
        return "small", None, size, ""

    img = normalize(img)
    phash = str(imagehash.phash(img))
    hash_value = int(phash, 16)
    if is_similar(hash_value, kept_hashes):
        return "duplicate", None, size, phash
    if is_similar(hash_value, test_val_hashes):
        return "leak", None, size, phash
    return "kept", img, size, phash


def clean_flower(flower, rows, keyword_names, kept_hashes, test_val_hashes):
    done = {row["raw_file"] for row in rows if row["raw_file"]}
    keyword_folders = sorted((RAW_DIR / flower).glob("*/"))
    new_files = [path for folder in keyword_folders for path in list_images(folder)
                 if path.relative_to(DATA).as_posix() not in done]
    new_files.sort(key=lambda path: path.stat().st_size, reverse=True)
    print(f"{flower}: {len(new_files)} ảnh mới…")

    number = sum(1 for row in rows if row["source"] == "web" and row["flower"] == flower)
    counts = Counter()
    for path in new_files:
        number += 1
        status, img, (width, height), phash = check(path, kept_hashes, test_val_hashes)
        name = f"{flower}_web_{number:04d}"

        if status == "kept":
            dest = CLEAN_DIR / flower / f"{name}.jpg"
            dest.parent.mkdir(parents=True, exist_ok=True)
            img.save(dest, "JPEG", quality=95)
            kept_hashes.append(int(phash, 16))
        else:
            dest = REMOVED_DIR / status / flower / f"{name}{path.suffix.lower()}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)

        counts[status] += 1
        rows.append({
            "filename": dest.relative_to(DATA).as_posix(),
            "flower": flower, "source": "web",
            "keyword": keyword_names.get((flower, path.parent.name), path.parent.name),
            "width": width, "height": height,
            "phash": phash, "status": status, "split": "",
            "raw_file": path.relative_to(DATA).as_posix(),
        })
    return counts


if __name__ == "__main__":
    rows = read_manifest()
    if not any(row["source"] == "tf_flowers" for row in rows):
        raise SystemExit("manifest.csv chưa có ảnh TF Flowers: chạy python data_tool/build_tf_manifest.py trước.")

    if not CRAWL_LOG.exists():
        raise SystemExit("Chưa có data/crawl_log.csv: chạy python data_tool/crawl.py trước.")
    keyword_names = read_keyword_names()

    kept_hashes = [int(row["phash"], 16) for row in rows if row["source"] == "web" and row["status"] == "kept"]
    test_val_hashes = [int(row["phash"], 16) for row in rows
                       if row["source"] == "tf_flowers" and row["split"] in ("val", "test")]

    run_counts = Counter()
    for flower in FLOWERS:
        counts = clean_flower(flower, rows, keyword_names, kept_hashes, test_val_hashes)
        run_counts.update({(flower, status): n for status, n in counts.items()})
        write_manifest(rows)

    print_table("Lần chạy này (tổng = số ảnh mới xử lý):", run_counts, STATUSES)
    all_counts = Counter((row["flower"], row["status"]) for row in rows if row["source"] == "web")
    print_table("Toàn bộ ảnh web trong manifest:", all_counts, STATUSES)
    print("\nMỗi loài cần ≥ 300 ảnh kept sau khi duyệt tay. Tiếp theo: chạy screen.py để CLIP sàng lọc trước.")
