#!/usr/bin/env python3
"""
listing-vision-audit — Step 2: Blind Multimodal VLM Product Image Audit.

Feeds ONLY the hero image (ZERO title, ZERO bullet points) into a Vision-Language Model
to test what multimodal shopping search (like Amazon Rufus / visual search) can actually
verify from the image alone.

Supports 3 zero-lock-in backends:
  - --provider mlx     : 100% free & offline on Apple Silicon (mlx-vlm + Qwen2.5-VL-3B-Instruct-4bit)
  - --provider ollama  : 100% free & offline on Mac/Windows/Linux (e.g. qwen2.5vl:7b / llava)
  - --provider openai  : Any OpenAI-compatible vision API (OPENAI_API_KEY + optional OPENAI_BASE_URL)

Usage:
  uvx --from mlx-vlm python vlm_blind_audit.py data/public_tumbler_50_listings.csv --provider mlx --out outputs/vlm_blind_audit.json
"""
import argparse
import base64
import csv
import io
import json
import os
import re
import tempfile
import time
import urllib.request
from pathlib import Path

from PIL import Image


def prepare_vlm_image(img_path: Path, max_side: int = 560) -> tuple[Path, bytes]:
    """Resize large 1500px hero images to <= max_side while preserving aspect ratio.
    Cuts Apple Silicon MLX-VLM inference from ~100s/img down to ~4s/img without losing text legibility."""
    with Image.open(img_path) as im:
        im = im.convert("RGB")
        if max(im.size) > max_side:
            im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=90)
        jpg_bytes = buf.getvalue()
    tmp = Path(tempfile.gettempdir()) / f"lva_vlm_{img_path.stem}_{max_side}.jpg"
    tmp.write_bytes(jpg_bytes)
    return tmp, jpg_bytes

BLIND_PROMPT = """You are a strict ecommerce multimodal search auditor. Look ONLY at this product hero image (you have NO title or listing text).
Return ONLY one valid JSON object with these exact keys (no markdown fences, no extra commentary):
{
  "product_type": "short 2-5 word product name you see",
  "can_verify_exact_capacity": true or false (true ONLY if a clear ounce/ml number or unmistakable scale object is visible in the image),
  "visible_capacity_text": "exact oz/ml printed or visible, else 'none'",
  "visible_material": "stainless_steel | ceramic | glass | plastic | unclear",
  "has_scale_reference": true or false (true ONLY if a hand, ruler, cup-holder, or everyday size object appears beside the product),
  "has_overlay_text_or_badge": true or false (true if promotional text, badges, icons, or callout labels are overlaid on the photo),
  "has_extra_props_or_lifestyle_bg": true or false (true if non-white lifestyle scene or extra unincluded props appear),
  "blind_clarity_score": integer 1 to 5 (5 = crystal clear product + lid/handle + material + clean framing),
  "blind_risk_note": "one concise sentence <= 14 words noting the #1 visual ambiguity for AI search"
}"""


def extract_json_obj(raw: str) -> dict:
    s = raw.strip()
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.I)
    s = re.sub(r"\s*```$", "", s)
    m = re.search(r"\{[\s\S]*\}", s)
    if m:
        candidate = m.group(0)
        try:
            return json.loads(candidate)
        except Exception:
            # Repair trailing commas or single quotes
            repaired = re.sub(r",\s*}", "}", candidate)
            try:
                return json.loads(repaired)
            except Exception:
                pass
    # Regex field fallback so a single malformed quote never crashes a 50-image batch
    def g_bool(key, default=False):
        mm = re.search(rf'"{key}"\s*:\s*(true|false)', s, re.I)
        return (mm.group(1).lower() == "true") if mm else default

    def g_str(key, default="unclear"):
        mm = re.search(rf'"{key}"\s*:\s*"([^"]*)"', s)
        return mm.group(1).strip() if mm else default

    def g_int(key, default=3):
        mm = re.search(rf'"{key}"\s*:\s*(\d)', s)
        return int(mm.group(1)) if mm else default

    return {
        "product_type": g_str("product_type", "insulated tumbler"),
        "can_verify_exact_capacity": g_bool("can_verify_exact_capacity", False),
        "visible_capacity_text": g_str("visible_capacity_text", "none"),
        "visible_material": g_str("visible_material", "unclear"),
        "has_scale_reference": g_bool("has_scale_reference", False),
        "has_overlay_text_or_badge": g_bool("has_overlay_text_or_badge", False),
        "has_extra_props_or_lifestyle_bg": g_bool("has_extra_props_or_lifestyle_bg", False),
        "blind_clarity_score": g_int("blind_clarity_score", 3),
        "blind_risk_note": g_str("blind_risk_note", "No visible size or capacity cue in hero image."),
    }


def make_runner(provider: str, model_id: str, max_side: int = 560):
    if provider == "mlx":
        import mlx.core as mx
        from mlx_vlm import generate, load
        from mlx_vlm.prompt_utils import apply_chat_template
        from mlx_vlm.utils import load_config

        t0 = time.time()
        model, processor = load(model_id)
        config = load_config(model_id)
        print(f"[vlm-mlx] Loaded {model_id} in {time.time()-t0:.1f}s (max_side={max_side}px)", flush=True)

        def run_mlx(img_path: Path) -> str:
            resized_path, _ = prepare_vlm_image(img_path, max_side=max_side)
            prompt = apply_chat_template(processor, config, BLIND_PROMPT, num_images=1)
            out = generate(model, processor, prompt, [str(resized_path)], max_tokens=220, temperature=0.0, verbose=False)
            text = out.text if hasattr(out, "text") else str(out)
            mx.clear_cache()
            return text

        return run_mlx

    elif provider == "ollama":
        base = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")

        def run_ollama(img_path: Path) -> str:
            _, jpg_bytes = prepare_vlm_image(img_path, max_side=max_side)
            b64 = base64.b64encode(jpg_bytes).decode("ascii")
            payload = json.dumps({
                "model": model_id,
                "prompt": BLIND_PROMPT,
                "images": [b64],
                "stream": False,
                "options": {"temperature": 0},
            }).encode("utf-8")
            req = urllib.request.Request(f"{base}/api/generate", data=payload, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode("utf-8")).get("response", "")

        return run_ollama

    elif provider == "openai":
        api_key = os.environ.get("OPENAI_API_KEY", "")
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required for --provider openai")

        def run_openai(img_path: Path) -> str:
            _, jpg_bytes = prepare_vlm_image(img_path, max_side=max_side)
            b64 = base64.b64encode(jpg_bytes).decode("ascii")
            payload = json.dumps({
                "model": model_id,
                "temperature": 0,
                "max_tokens": 220,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": BLIND_PROMPT},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                    ],
                }],
            }).encode("utf-8")
            req = urllib.request.Request(
                f"{base}/chat/completions",
                data=payload,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            )
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"]

        return run_openai

    raise ValueError(f"Unsupported provider: {provider}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path")
    ap.add_argument("--provider", default="mlx", choices=["mlx", "ollama", "openai"])
    ap.add_argument("--model", default="")
    ap.add_argument("--out", default="outputs/vlm_blind_audit.json")
    ap.add_argument("--max-side", type=int, default=560)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    default_models = {
        "mlx": "mlx-community/Qwen2.5-VL-3B-Instruct-4bit",
        "ollama": "qwen2.5vl:7b",
        "openai": "gpt-4o-mini",
    }
    model_id = args.model or default_models[args.provider]
    csv_path = Path(args.csv_path).resolve()
    base_dir = csv_path.parent.parent
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    cache = json.loads(out_path.read_text("utf-8")) if out_path.exists() else {}
    rows = list(csv.DictReader(csv_path.open("r", encoding="utf-8")))
    if args.limit > 0:
        rows = rows[: args.limit]

    # Re-audit if parent_asin changed for an item_id (e.g. after dataset cleaning)
    pending = [r for r in rows if r["item_id"] not in cache or cache[r["item_id"]].get("parent_asin") != r["parent_asin"]]
    print(f"[vlm-blind] total={len(rows)} cached={len(rows)-len(pending)} pending={len(pending)} provider={args.provider} model={model_id}", flush=True)

    runner = make_runner(args.provider, model_id, max_side=args.max_side) if pending else None
    for idx, row in enumerate(rows, 1):
        iid = row["item_id"]
        if iid in cache and cache[iid].get("parent_asin") == row["parent_asin"]:
            continue
        img_p = base_dir / row["local_image"]
        t1 = time.time()
        raw = runner(img_p)
        parsed = extract_json_obj(raw)
        parsed["item_id"] = iid
        parsed["parent_asin"] = row["parent_asin"]
        parsed["model"] = model_id
        cache[iid] = parsed
        out_path.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
        print(
            f"  [{idx}/{len(rows)}] {iid} cap_vis={parsed['can_verify_exact_capacity']} "
            f"scale={parsed['has_scale_reference']} badge={parsed['has_overlay_text_or_badge']} "
            f"score={parsed['blind_clarity_score']} ({time.time()-t1:.1f}s)",
            flush=True,
        )

    print(f"[vlm-blind] Complete -> {out_path} ({len(cache)}/{len(rows)} audited)")


if __name__ == "__main__":
    main()
