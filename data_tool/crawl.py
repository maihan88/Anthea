import argparse
import csv
import json
import time
from datetime import date

import requests

from common import BASE, CRAWL_LOG, DATA, FLOWERS, RAW_DIR, folder_name, list_images

KEYWORDS_FILE = BASE / "data_tool" / "keywords.json"
SOURCES_FILE = DATA / "inat_sources.csv"
API_URL = "https://api.inaturalist.org/v1/observations"
session = requests.Session()
session.headers["User-Agent"] = "Anthea (do an sinh vien: phan loai 5 loai hoa)"


def fetch_observations(taxon, page):
    params = {
        "taxon_id": taxon["taxon_id"],
        "photos": "true",
        "photo_licensed": "true",
        "term_id": 12, "term_value_id": 13,
        "per_page": 200, "page": page,
    }
    params.update(taxon.get("params", {}))
    time.sleep(1)
    response = session.get(API_URL, params=params, timeout=30)
    response.raise_for_status()
    return response.json()["results"]


def download(url, path):
    try:
        response = session.get(url, timeout=30)
        response.raise_for_status()
    except requests.RequestException as error:
        print(f"  bỏ qua {url}: {error}")
        return False
    path.write_bytes(response.content)
    return True


def write_csv_row(file, header, row):
    is_new = not file.exists()
    with open(file, "a", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        if is_new:
            writer.writerow(header)
        writer.writerow(row)


def crawl_taxon(flower, taxon, max_num):
    keyword = f"iNaturalist: {taxon['name']}"
    folder = RAW_DIR / flower / folder_name(keyword)
    folder.mkdir(parents=True, exist_ok=True)
    count = len(list_images(folder))

    page = 1
    while count < max_num:
        observations = fetch_observations(taxon, page)
        if not observations:
            break
        for obs in observations:
            photo = obs["photos"][0]
            path = folder / f"{photo['id']}.jpg"
            if path.exists():
                continue
            if download(photo["url"].replace("square", "medium"), path):
                write_csv_row(SOURCES_FILE, ["flower", "file", "observation", "license", "attribution"], [
                    flower, path.relative_to(DATA).as_posix(),
                    f"https://www.inaturalist.org/observations/{obs['id']}",
                    photo["license_code"], photo["attribution"],
                ])
                count += 1
            if count >= max_num:
                break
        page += 1

    write_csv_row(CRAWL_LOG, ["date", "flower", "keyword", "requested", "downloaded"],
                  [date.today().isoformat(), flower, keyword, max_num, count])
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tải ảnh hoa từ iNaturalist")
    parser.add_argument("flowers", nargs="*", default=FLOWERS, help="mã loài, bỏ trống = tất cả")
    parser.add_argument("--max", type=int, help="số ảnh mỗi loài trên iNaturalist, bỏ trống = theo keywords.json")
    args = parser.parse_args()

    keywords = json.loads(KEYWORDS_FILE.read_text(encoding="utf-8"))
    for flower in args.flowers:
        if flower not in FLOWERS:
            raise SystemExit(f"Không có loài '{flower}'. Các mã loài: {', '.join(FLOWERS)}")

        for taxon in keywords[flower]:
            max_num = args.max or taxon["max"]
            count = crawl_taxon(flower, taxon, max_num)
            print(f"{flower:11} {taxon['name']:22} có {count}/{max_num} ảnh")

    print(f"\nXong. Số ảnh từng loài: {CRAWL_LOG.relative_to(BASE)}; nguồn từng ảnh: {SOURCES_FILE.relative_to(BASE)}")
