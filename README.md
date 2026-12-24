# listing-vision-audit

> **Moved / 已迁移 (2026-12-24):** This project has been consolidated into the unified open-source Amazon seller tools monorepo:
> - Source: https://github.com/Martin075601/amazon-seller-tools/tree/main/listing-vision-audit
> - Tools hub: https://martin075601.github.io/amazon-seller-tools/
>
> This repository is archived and read-only. Please use the monorepo for updates.


> **Free, local, zero-lock-in multimodal product hero-image auditor for ecommerce sellers.**
> Combines deterministic **Pillow/NumPy optical pixel geometry** + **blind Vision-Language Model (VLM) inspection** (image-only, ZERO title/bullet text) to surface what AI shopping search (Amazon Rufus, Google Lens, visual search) actually sees — and misses — on your hero images.

[![License: MIT](https://img.shields.io/badge/License-MIT-111111.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-FF4500.svg)](https://www.python.org/)
[![Offline Apple Silicon MLX](https://img.shields.io/badge/MLX--VLM-Offline%20%240-111111.svg)](https://github.com/Blaizzy/mlx-vlm)

**Video walkthrough**: [YouTube](https://www.youtube.com/watch?v=5sXM2awAguI) (English) · [Bilibili](https://www.bilibili.com/video/BV1XgU7zgEcN/) (中文) · More on [X](https://x.com/MartinCat754)

---

## Real 50-Listing Public Benchmark Receipt

We audited **50 real public Amazon drinkware listings** (`rating_number >= 80`, sampled from the public academic [McAuley-Lab/Amazon-Reviews-2023](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023) `Home_and_Kitchen` metadata) locally on Apple Silicon (`mlx-community/Qwen2.5-VL-3B-Instruct-4bit`, **$0 API cost**):

| Audit Dimension | Observed Count | Share | Why It Matters for AI Search & CTR |
|---|---:|---:|---|
| **Listings with ≥ 1 visual blindspot or optical flag** | **48 / 50** | **96.0%** | Even 10,000+ review bestsellers leave major visual ambiguities |
| **Zero scale / size reference** (no hand, cup-holder, or packaging scale) | **40 / 50** | **80.0%** | Visual search & mobile buyers cannot distinguish 12oz from 40oz |
| **Title states capacity (`oz/ml`), hero image CANNOT verify it** | **27 / 37** | **73.0%** | Blind multimodal models fail to ground your headline spec in pixels |
| **Non-square framing** (`aspect_ratio < 0.85` tight skinny cutouts) | **25 / 50** | **50.0%** | Wastes horizontal mobile feed real estate (e.g. `437 × 1500 px`) |
| **Overlay text, badges, or extra unincluded lifestyle props** | **8 / 50** | **16.0%** | Triggers policy risk or pack-count hallucination |
| **Pure-white background compliance fail** (corner-seeded BFS flood-fill) | **7 / 50** | **14.0%** | Non-white canvas / harsh shadows on primary slot |
| **Low-resolution zoom fail** (`max(width, height) < 1000 px`) | **7 / 50** | **14.0%** | Disables Amazon hover-zoom (e.g. `243 × 500`, `470 × 919`) |
| **Title material vs. blind VLM visual mismatch** | **4 / 40** | **10.0%** | Exterior texture hides interior spec (e.g. bamboo shell vs. steel liner) |

Average blind clarity score: **3.28 / 5.0**.

---

## Architecture (Separate Optical Math from Vision AI)

1. **`optical_audit.py` — Deterministic Pixel Math (CPU, < 1 sec for 50 images)**
   - Corner-seeded BFS pure-white background flood-fill (avoids false positives on tight Amazon `_AC_SL1500_` crops)
   - Resolution zoom check (`>= 1000 px`), aspect ratio balance (`>= 0.85`), foreground fill ratio & exact optical bounding box `[x1, y1, x2, y2]`
2. **`vlm_blind_audit.py` — Zero-Text Blind Multimodal Audit (3 Backends)**
   - Feeds **ONLY the hero image** (no title, no bullets) into a VLM to test whether capacity, material, scale, badges, and props are visually verifiable
   - Incremental JSON checkpoint cache (safe to pause/resume anytime) + automatic `384px` resizing for fast local inference
   - Zero vendor lock-in: `--provider mlx` (Apple Silicon $0), `--provider ollama` (Mac/Win/Linux $0), or `--provider openai` (any OpenAI-compatible Vision API)
3. **`report_builder.py` — Deterministic Aggregator + Offline Interactive Dashboards**
   - Cross-checks title claims (`oz/ml`, material) against blind VLM observations in pure Python (zero LLM arithmetic)
   - Generates self-contained bilingual offline HTML dashboards (`outputs/vision_audit_dashboard_zh.html` & `outputs/vision_audit_dashboard_en.html`) with live clickable optical bounding-box overlays, plus `outputs/audit_receipt.json` & `outputs/audit_summary.csv`.

---

## Quick Start

### 1. Clone & Download the 50 Public Sample Hero Images
```bash
git clone https://github.com/Martin075601/listing-vision-audit
cd listing-vision-audit
python3 fetch_sample_dataset.py data/public_tumbler_50_listings.csv
```
*(Or point the scripts directly at your own CSV with columns: `item_id,parent_asin,rating,rating_number,title,title_capacity,features_snippet,image_url,local_image`.)*

### 2. Step 1 — Deterministic Optical Audit (CPU, Free)
```bash
uvx --from pillow --with numpy python optical_audit.py data/public_tumbler_50_listings.csv --out outputs/optical_audit.json
```

### 3. Step 2 — Blind VLM Audit (Pick Your Backend)
```bash
# Option A: Apple Silicon Mac (100% free & offline via MLX-VLM)
uvx --from mlx-vlm --with pillow python vlm_blind_audit.py data/public_tumbler_50_listings.csv --provider mlx --max-side 384 --out outputs/vlm_blind_audit.json

# Option B: Ollama (Mac / Windows / Linux, 100% free & offline)
ollama pull qwen2.5vl:7b
uvx --from pillow python vlm_blind_audit.py data/public_tumbler_50_listings.csv --provider ollama --model qwen2.5vl:7b --out outputs/vlm_blind_audit.json

# Option C: Any OpenAI-compatible Vision API
export OPENAI_API_KEY="YOUR_API_KEY"
uvx --from pillow python vlm_blind_audit.py data/public_tumbler_50_listings.csv --provider openai --model gpt-4o-mini --out outputs/vlm_blind_audit.json
```

### 4. Step 3 — Build Receipt JSON, CSV & Interactive Offline Dashboards
```bash
python3 report_builder.py data/public_tumbler_50_listings.csv
open outputs/vision_audit_dashboard_en.html   # or vision_audit_dashboard_zh.html
```

---

## License

MIT License — free for commercial and personal use. Built by [Martin Chen](https://github.com/Martin075601).
*(Sample metadata references public academic dataset `McAuley-Lab/Amazon-Reviews-2023`; raw images are not redistributed in this repository and are fetched locally on demand via `fetch_sample_dataset.py`.)*
