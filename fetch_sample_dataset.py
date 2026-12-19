#!/usr/bin/env python3
"""
listing-vision-audit — Dataset Fetcher & Drinkware Hygiene Filter.

Downloads real public Amazon drinkware hero images referenced in
data/public_tumbler_50_listings.csv, or refreshes off-topic/profanity slots
from the public academic McAuley-Lab/Amazon-Reviews-2023 metadata stream.
"""
import argparse
import csv
import json
import re
import urllib.request
from pathlib import Path

HF_URL = "https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/resolve/main/raw/meta_categories/meta_Home_and_Kitchen.jsonl"

INCLUDE_RE = re.compile(r"\b(tumbler|travel mug|water bottle|insulated.*(?:bottle|mug|cup|flask)|thermos|coffee mug)\b", re.I)
EXCLUDE_RE = re.compile(
    r"\b(sticker|stickers|organizer|rack|drainer|holder|coffee maker|brew|lunch\s*(?:box|bag|kit)|"
    r"tote|carrier|cooler\s*bag|sandwich|bathroom|soap|toothbrush|sleeve|coolie|straws?\s+clear|brush|replacement\s+lid|coaster|"
    r"pitcher|carafe|decanter|kettle|teapot|fuck|shit|bitch|asshole|damn|crap)\b",
    re.I,
)
CAP_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:oz|ounce|ounces|ml)\b", re.I)


def download_image(url: str, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read()
        if len(data) < 5000:
            return False
        dest.write_bytes(data)
        return True
    except Exception:
        return False


def refresh_dirty_slots(csv_path: Path, base_dir: Path, dirty_ids: list[str]):
    rows = list(csv.DictReader(csv_path.open("r", encoding="utf-8")))
    existing_asins = {r["parent_asin"] for r in rows}
    slots = [r for r in rows if r["item_id"] in dirty_ids]
    print(f"[fetch] Refreshing {len(slots)} off-topic/dirty slots from public Amazon-Reviews-2023...")

    replacements = []
    req = urllib.request.Request(HF_URL, headers={"User-Agent": "Mozilla/5.0"})
    scanned = 0
    with urllib.request.urlopen(req, timeout=60) as resp:
        for raw_line in resp:
            scanned += 1
            if len(replacements) >= len(slots):
                break
            try:
                obj = json.loads(raw_line.decode("utf-8"))
            except Exception:
                continue
            asin = str(obj.get("parent_asin") or "").strip()
            if not asin or asin in existing_asins:
                continue
            rating_num = int(obj.get("rating_number") or 0)
            if rating_num < 80:
                continue
            title = str(obj.get("title") or "").strip()
            if not INCLUDE_RE.search(title) or EXCLUDE_RE.search(title):
                continue
            imgs = obj.get("images") or []
            hi_url = ""
            for im in imgs:
                u = im.get("hi_res") or im.get("large") or ""
                if u.startswith("http") and ("_SL1" in u or "_AC_" in u):
                    hi_url = u
                    break
            if not hi_url:
                continue
            m_cap = CAP_RE.search(title)
            cap = f"{m_cap.group(1)} oz" if (m_cap and "ml" not in m_cap.group(0).lower()) else (m_cap.group(0) if m_cap else "")
            feats = " | ".join(str(x).strip() for x in (obj.get("features") or [])[:4])[:350]
            existing_asins.add(asin)
            replacements.append({
                "parent_asin": asin,
                "rating": obj.get("average_rating") or "",
                "rating_number": rating_num,
                "title": title,
                "title_capacity": cap,
                "features_snippet": feats,
                "image_url": hi_url,
            })
            print(f"  + found [{len(replacements)}/{len(slots)}] {asin} ({rating_num} rev): {title[:68]}")

    for slot, rep in zip(slots, replacements):
        old_img = base_dir / slot["local_image"]
        if old_img.exists():
            old_img.unlink()
        new_rel = f"data/images/{slot['item_id']}_{rep['parent_asin']}.jpg"
        ok = download_image(rep["image_url"], base_dir / new_rel)
        if not ok:
            raise RuntimeError(f"Failed downloading {rep['image_url']}")
        slot.update(rep)
        slot["local_image"] = new_rel

    fieldnames = ["item_id", "parent_asin", "rating", "rating_number", "title", "title_capacity", "features_snippet", "image_url", "local_image"]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    print(f"[fetch] Cleanly updated {len(slots)} slots after scanning {scanned} metadata rows.")


def download_all(csv_path: Path, base_dir: Path):
    rows = list(csv.DictReader(csv_path.open("r", encoding="utf-8")))
    done = 0
    for r in rows:
        dest = base_dir / r["local_image"]
        if dest.exists() and dest.stat().st_size > 5000:
            done += 1
            continue
        if download_image(r["image_url"], dest):
            done += 1
            print(f"  downloaded {r['item_id']} -> {r['local_image']}")
    print(f"[fetch] Verified {done}/{len(rows)} local hero images.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path", nargs="?", default="data/public_tumbler_50_listings.csv")
    ap.add_argument("--refresh-ids", nargs="*", default=[])
    args = ap.parse_args()
    csv_path = Path(args.csv_path).resolve()
    base_dir = csv_path.parent.parent
    if args.refresh_ids:
        refresh_dirty_slots(csv_path, base_dir, args.refresh_ids)
    else:
        download_all(csv_path, base_dir)


if __name__ == "__main__":
    main()
