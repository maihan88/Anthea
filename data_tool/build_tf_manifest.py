import json
from collections import Counter

import imagehash
from PIL import Image

from common import BASE, DATA, FLOWERS, SPLITS, TF_DIR, list_images, print_table, read_manifest, write_manifest


def build_rows():
    rows = []
    for split in SPLITS:
        for flower in FLOWERS:
            for path in list_images(TF_DIR / split / flower):
                with Image.open(path) as img:
                    width, height = img.size
                    phash = str(imagehash.phash(img))
                rows.append({
                    "filename": path.relative_to(DATA).as_posix(),
                    "flower": flower, "source": "tf_flowers", "keyword": "",
                    "width": width, "height": height, "phash": phash,
                    "status": "kept", "split": split, "raw_file": "",
                })
            print(f"  {split}/{flower}: xong")
    return rows


def check_with_model_info(rows):
    model_info = json.loads((BASE / "models" / "v2-khac" / "model_info.json").read_text(encoding="utf-8"))
    expected = model_info["num_images"]["test"]

    all_match = True
    for flower in FLOWERS:
        actual = 0
        for row in rows:
            if row["split"] == "test" and row["flower"] == flower:
                actual = actual + 1
        if actual != expected[flower]:
            print(f"  {flower}: tập test có {actual} ảnh, model_info.json ghi {expected[flower]}")
            all_match = False

    if all_match:
        print("\nTập test 5 loài hoa khớp num_images trong model_info.json.")
    else:
        print("\nLỆCH tập test 5 loài hoa so với model_info.json — kiểm tra lại thư mục data/tf_flowers_split/!")


if __name__ == "__main__":
    if not TF_DIR.exists():
        raise SystemExit(f"Chưa có {TF_DIR}: tải tf_flowers_split.zip từ Drive và giải nén vào đó.")

    print("Đang tính kích thước và phash cho ảnh TF Flowers…")
    tf_rows = build_rows()
    web_rows = [row for row in read_manifest() if row["source"] != "tf_flowers"]
    write_manifest(tf_rows + web_rows)

    print_table("Số ảnh TF Flowers:", Counter((row["flower"], row["split"]) for row in tf_rows), SPLITS)
    check_with_model_info(tf_rows)
    print(f"Đã ghi {len(tf_rows)} dòng tf_flowers (giữ {len(web_rows)} dòng web) vào data_tool/manifest.csv")
