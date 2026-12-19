#!/usr/bin/env python3
"""
listing-vision-audit — Step 3: Deterministic Aggregator & Brand 2.0 Neo-Swiss Interactive Dashboard.

Combines deterministic pixel metrics (optical_audit.json) + blind VLM outputs (vlm_blind_audit.json)
against real public listing titles (CSV) with ZERO LLM math.

Outputs:
  - outputs/audit_receipt.json
  - outputs/audit_summary.csv
  - outputs/vision_audit_dashboard_zh.html  (Brand 2.0 Direction C Neo-Swiss Brutalist Grid)
  - outputs/vision_audit_dashboard_en.html  (Brand 2.0 Direction C Neo-Swiss Brutalist Grid)
"""
import argparse
import base64
import csv
import html
import json
import re
from pathlib import Path


def detect_title_material(title: str, feats: str) -> str:
    txt = f"{title} {feats}".lower()
    if "stainless" in txt or "steel" in txt or "metal" in txt:
        return "stainless_steel"
    if "ceramic" in txt or "porcelain" in txt or "stoneware" in txt:
        return "ceramic"
    if "glass" in txt or "crystal" in txt:
        return "glass"
    if "plastic" in txt or "acrylic" in txt or "tritan" in txt or "vinyl" in txt:
        return "plastic"
    return "unspecified"


def build_dashboard_html(records: list[dict], summary: dict, lang: str, base_dir: Path) -> str:
    is_zh = lang == "zh"
    title_txt = "50 张公开热卖商品主图 · 多模态视觉盲测体检看板" if is_zh else "50 Public Amazon Hero Images · Multimodal Vision Audit"
    sub_txt = (
        "确定性像素审计 + 本地免费 Qwen2.5-VL 盲测读图（零标题输入）· 点击任意缺陷筛选逐条溯源"
        if is_zh
        else "Deterministic pixel checks + local offline Qwen2.5-VL blind test (zero title input) · Click any filter to inspect rows"
    )

    # Encode tiny base64 thumbnails (<= 240px already small enough, or use relative path for lightweight single-file)
    js_records = []
    for r in records:
        img_p = base_dir / r["local_image"]
        b64 = ""
        if img_p.exists():
            b64 = "data:image/jpeg;base64," + base64.b64encode(img_p.read_bytes()).decode("ascii")
        js_records.append({
            "id": r["item_id"],
            "asin": r["parent_asin"],
            "reviews": r["rating_number"],
            "rating": r["rating"],
            "title": r["title"][:95],
            "title_cap": r["title_capacity"] or "—",
            "title_mat": r["title_material"],
            "vlm_type": r["vlm_product_type"],
            "vlm_mat": r["vlm_material"],
            "cap_blind": r["capacity_blind_fail"],
            "no_scale": r["no_scale_ref"],
            "mat_mismatch": r["material_mismatch"],
            "non_white": r["non_white_bg"],
            "overlay_or_props": r["overlay_or_props"],
            "low_res": r["low_res"],
            "score": r["blind_clarity_score"],
            "risk": r["blind_risk_note"],
            "dims": f"{r['width']}×{r['height']}",
            "fill": f"{int(round(r['fg_area_ratio'] * 100))}%",
            "bbox": r["bbox_norm"],
            "thumb": b64,
        })

    checks = [
        ("cap_blind", "容量/尺码盲区（标题写了容量，AI 看图读不出）" if is_zh else "Capacity Blind Spot (in title, invisible in hero image)", summary["capacity_blind_fail"], summary["capacity_titled_total"]),
        ("no_scale", "缺少实物比例参照（无手持/杯架/尺寸标尺）" if is_zh else "Zero Scale Reference (no hand, ruler, or cupholder cue)", summary["no_scale_ref"], summary["total"]),
        ("overlay_or_props", "主图含文字/贴纸徽章或多余场景道具" if is_zh else "Overlaid Text/Badges or Extra Unincluded Props", summary["overlay_or_props"], summary["total"]),
        ("mat_mismatch", "材质识别错位/模糊（盲测材质与标题不符）" if is_zh else "Material Ambiguity / Mismatch vs. Listing Title", summary["material_mismatch"], summary["material_titled_total"]),
        ("non_white", "非纯白底主图（四角检测未通过 Amazon 白底规范）" if is_zh else "Non-Pure-White Background (failed 4-corner check)", summary["non_white_bg"], summary["total"]),
        ("low_res", "分辨率低于 1000px（无法触发亚马逊悬停放大）" if is_zh else "Low Resolution (< 1000px hover-zoom threshold)", summary["low_res"], summary["total"]),
    ]

    bars_html = []
    for key, lbl, cnt, denom in checks:
        pct = round((cnt / max(1, denom)) * 100, 1)
        hot = pct >= 30.0
        bars_html.append(f"""
        <div class="bar-item" data-filter="{key}" onclick="applyFilter('{key}')">
          <div class="bar-top">
            <span class="bar-lbl">{html.escape(lbl)}</span>
            <span class="bar-val {'hot' if hot else ''}">{pct}% ({cnt}/{denom})</span>
          </div>
          <div class="bar-track"><div class="bar-fill {'hot' if hot else ''}" style="width:{min(100, pct)}%"></div></div>
        </div>""")

    return f"""<!doctype html>
<html lang="{'zh-CN' if is_zh else 'en'}">
<head>
<meta charset="utf-8" />
<title>{html.escape(title_txt)}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "SF Pro Display", "Helvetica Neue", sans-serif;
    background: #ecece6; color: #111111; padding: 28px;
  }}
  .sheet {{
    max-width: 1380px; margin: 0 auto; border: 2px solid #111111; background: #f4f4ef;
  }}
  .top-bar {{
    background: #111111; color: #ecece6; padding: 12px 22px;
    display: flex; justify-content: space-between; align-items: center;
    font-family: "SF Mono", Menlo, monospace; font-size: 13px; font-weight: 800; letter-spacing: 0.08em;
  }}
  .top-bar .accent {{ color: #ff4500; }}
  .hero-grid {{
    display: grid; grid-template-columns: 1fr 480px; border-bottom: 2px solid #111111;
  }}
  .hero-title {{ padding: 24px 26px; border-right: 2px solid #111111; }}
  .hero-title h1 {{ font-size: 30px; font-weight: 900; line-height: 1.15; letter-spacing: -0.02em; }}
  .hero-title p {{ margin-top: 8px; font-size: 14px; color: #4b5563; font-weight: 600; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); }}
  .kpi {{
    padding: 18px 14px; border-right: 1.5px solid #111111; display: flex; flex-direction: column; justify-content: center; text-align: center;
  }}
  .kpi:last-child {{ border-right: none; background: #ff4500; color: #ffffff; }}
  .kpi .num {{ font-size: 34px; font-weight: 900; line-height: 1; letter-spacing: -0.03em; }}
  .kpi .lbl {{ font-size: 11px; font-weight: 800; margin-top: 6px; font-family: "SF Mono", monospace; text-transform: uppercase; }}

  .mid-grid {{ display: grid; grid-template-columns: 1.25fr 0.75fr; border-bottom: 2px solid #111111; }}
  .bars-col {{ padding: 22px 26px; border-right: 2px solid #111111; }}
  .sec-cap {{
    font-family: "SF Mono", Menlo, monospace; font-size: 12px; font-weight: 900; letter-spacing: 0.08em;
    text-transform: uppercase; margin-bottom: 14px; display: flex; justify-content: space-between;
  }}
  .bar-item {{
    padding: 10px 12px; border: 1.5px solid transparent; cursor: pointer; margin-bottom: 8px; transition: all 0.15s;
  }}
  .bar-item:hover, .bar-item.active {{ border-color: #111111; background: #ffffff; }}
  .bar-top {{ display: flex; justify-content: space-between; font-size: 14px; font-weight: 800; margin-bottom: 6px; }}
  .bar-val.hot {{ color: #ff4500; }}
  .bar-track {{ height: 14px; background: #dfdfd8; border: 1.5px solid #111111; }}
  .bar-fill {{ height: 100%; background: #111111; }}
  .bar-fill.hot {{ background: #ff4500; }}

  .inspector-col {{ padding: 22px 24px; background: #ecece6; display: flex; flex-direction: column; gap: 12px; }}
  .bbox-stage {{
    width: 100%; height: 280px; background: #ffffff; border: 2px solid #111111;
    display: flex; align-items: center; justify-content: center; position: relative; overflow: hidden;
  }}
  .bbox-wrap {{ position: relative; display: inline-block; max-height: 260px; max-width: 92%; }}
  .bbox-wrap img {{ display: block; max-height: 260px; max-width: 100%; }}
  .bbox-rect {{
    position: absolute; border: 3px solid #ff4500; pointer-events: none;
    box-shadow: 0 0 0 1px rgba(255,69,0,0.35);
  }}
  .insp-meta {{
    background: #111111; color: #ecece6; padding: 14px 16px; font-size: 13px; line-height: 1.55;
    font-family: "SF Mono", Menlo, monospace;
  }}
  .insp-meta .hl {{ color: #ff4500; font-weight: 900; }}

  .table-wrap {{ padding: 18px 24px 26px; }}
  .filter-pills {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }}
  .fp {{
    background: #ffffff; color: #111111; border: 1.5px solid #111111; padding: 6px 12px;
    font-size: 12px; font-weight: 800; cursor: pointer; font-family: "SF Mono", monospace;
  }}
  .fp.active {{ background: #111111; color: #ecece6; }}
  table {{ width: 100%; border-collapse: collapse; background: #ffffff; border: 1.5px solid #111111; font-size: 13px; }}
  th {{
    background: #111111; color: #ecece6; text-align: left; padding: 10px 12px;
    font-family: "SF Mono", Menlo, monospace; font-size: 11px; letter-spacing: 0.06em;
  }}
  td {{ padding: 10px 12px; border-top: 1px solid #d4d4cc; vertical-align: middle; font-weight: 600; }}
  tr.row-item {{ cursor: pointer; }}
  tr.row-item:hover, tr.row-item.selected {{ background: #fff1eb; }}
  .thumb-mini {{ width: 46px; height: 46px; object-fit: contain; border: 1px solid #111; background: #fff; }}
  .tag-fail {{ display: inline-block; background: #ff4500; color: #fff; font-size: 11px; font-weight: 800; padding: 2px 7px; margin: 1px 2px; font-family: "SF Mono", monospace; }}
  .tag-ok {{ display: inline-block; background: #111111; color: #ecece6; font-size: 11px; font-weight: 800; padding: 2px 7px; font-family: "SF Mono", monospace; }}
</style>
</head>
<body>
<div class="sheet">
  <div class="top-bar">
    <span>MARTIN CHEN // LISTING-VISION-AUDIT · ISSUE 05</span>
    <span class="accent">MODEL: {html.escape(summary["model"])} · ZERO TITLE INPUT</span>
  </div>
  <div class="hero-grid">
    <div class="hero-title">
      <h1>{html.escape(title_txt)}</h1>
      <p>{html.escape(sub_txt)}</p>
    </div>
    <div class="kpi-grid">
      <div class="kpi"><div class="num">{summary["total"]}</div><div class="lbl">{'公开主图' if is_zh else 'HERO IMGS'}</div></div>
      <div class="kpi"><div class="num">{summary["capacity_blind_pct"]}%</div><div class="lbl">{'容量盲区' if is_zh else 'CAP BLIND'}</div></div>
      <div class="kpi"><div class="num">{summary["no_scale_pct"]}%</div><div class="lbl">{'缺比例尺' if is_zh else 'NO SCALE'}</div></div>
      <div class="kpi"><div class="num">{summary["any_flag_pct"]}%</div><div class="lbl">{'含视觉盲点' if is_zh else 'FLAGGED'}</div></div>
    </div>
  </div>
  <div class="mid-grid">
    <div class="bars-col">
      <div class="sec-cap">
        <span>{'01 // 确定性光学 + 本地 VLM 盲测缺陷率（点击筛选）' if is_zh else '01 // OPTICAL + LOCAL VLM BLIND AUDIT RATES (CLICK TO FILTER)'}</span>
        <span>N = {summary["total"]}</span>
      </div>
      {''.join(bars_html)}
    </div>
    <div class="inspector-col">
      <div class="sec-cap"><span>{'02 // 光学边界框 + 盲测透视器' if is_zh else '02 // OPTICAL BBOX & BLIND INSPECTOR'}</span><span id="insp-id">P-01</span></div>
      <div class="bbox-stage">
        <div class="bbox-wrap">
          <img id="insp-img" src="" alt="Audited Hero" />
          <div id="insp-rect" class="bbox-rect"></div>
        </div>
      </div>
      <div class="insp-meta" id="insp-meta"></div>
    </div>
  </div>
  <div class="table-wrap">
    <div class="filter-pills">
      <button class="fp active" data-f="all" onclick="applyFilter('all')">{'ALL 全部' if is_zh else 'ALL'} ({summary["total"]})</button>
      <button class="fp" data-f="cap_blind" onclick="applyFilter('cap_blind')">{'容量盲区' if is_zh else 'CAP BLIND'} ({summary["capacity_blind_fail"]})</button>
      <button class="fp" data-f="no_scale" onclick="applyFilter('no_scale')">{'缺比例尺' if is_zh else 'NO SCALE'} ({summary["no_scale_ref"]})</button>
      <button class="fp" data-f="overlay_or_props" onclick="applyFilter('overlay_or_props')">{'贴纸/道具' if is_zh else 'BADGE/PROPS'} ({summary["overlay_or_props"]})</button>
      <button class="fp" data-f="mat_mismatch" onclick="applyFilter('mat_mismatch')">{'材质模糊' if is_zh else 'MAT MISMATCH'} ({summary["material_mismatch"]})</button>
      <button class="fp" data-f="non_white" onclick="applyFilter('non_white')">{'非纯白底' if is_zh else 'NON-WHITE'} ({summary["non_white_bg"]})</button>
      <button class="fp" data-f="low_res" onclick="applyFilter('low_res')">{'<1000px'} ({summary["low_res"]})</button>
    </div>
    <table>
      <thead>
        <tr>
          <th>ID</th><th>{'主图' if is_zh else 'IMG'}</th><th>ASIN / {'像素' if is_zh else 'RES'}</th>
          <th>{'标题容量 vs AI 盲测' if is_zh else 'TITLE CAP vs BLIND AI'}</th>
          <th>{'检出缺陷项' if is_zh else 'FLAGS DETECTED'}</th>
          <th>{'盲测风险备注' if is_zh else 'VLM BLIND NOTE'}</th>
        </tr>
      </thead>
      <tbody id="tbody"></tbody>
    </table>
  </div>
</div>
<script>
const DATA = {json.dumps(js_records, ensure_ascii=False)};
const IS_ZH = {'true' if is_zh else 'false'};
let curFilter = 'all';

function inspectRow(item) {{
  document.getElementById('insp-id').textContent = item.id + ' · ' + item.asin;
  const img = document.getElementById('insp-img');
  img.src = item.thumb;
  const [x1, y1, x2, y2] = item.bbox;
  const rect = document.getElementById('insp-rect');
  rect.style.left = (x1 * 100) + '%';
  rect.style.top = (y1 * 100) + '%';
  rect.style.width = Math.max(4, (x2 - x1) * 100) + '%';
  rect.style.height = Math.max(4, (y2 - y1) * 100) + '%';
  document.getElementById('insp-meta').innerHTML =
    '<div><span class="hl">' + item.id + '</span> | ' + item.dims + ' | FG ' + item.fill + ' | ★' + item.rating + ' (' + item.reviews + ')</div>' +
    '<div>' + (IS_ZH ? 'AI 盲测品类：' : 'VLM Sees: ') + '<strong>' + item.vlm_type + '</strong> (' + item.vlm_mat + ')</div>' +
    '<div>' + (IS_ZH ? '标题宣称容量：' : 'Title Cap: ') + item.title_cap + ' -> ' + (item.cap_blind ? '<span class="hl">' + (IS_ZH ? '盲测读不出 ✕' : 'INVISIBLE ✕') + '</span>' : 'OK ✓') + '</div>' +
    '<div style="margin-top:4px;color:#d1d5db;">' + item.risk + '</div>';
  document.querySelectorAll('tr.row-item').forEach(tr => tr.classList.toggle('selected', tr.dataset.id === item.id));
}}

function applyFilter(key) {{
  curFilter = key;
  document.querySelectorAll('.fp').forEach(b => b.classList.toggle('active', b.dataset.f === key));
  document.querySelectorAll('.bar-item').forEach(b => b.classList.toggle('active', b.dataset.filter === key));
  const list = key === 'all' ? DATA : DATA.filter(d => Boolean(d[key]));
  const tb = document.getElementById('tbody');
  tb.innerHTML = '';
  for (const r of list) {{
    const flags = [];
    if (r.cap_blind) flags.push(IS_ZH ? '容量盲区' : 'CAP_BLIND');
    if (r.no_scale) flags.push(IS_ZH ? '缺比例尺' : 'NO_SCALE');
    if (r.overlay_or_props) flags.push(IS_ZH ? '贴纸/道具' : 'BADGE/PROPS');
    if (r.mat_mismatch) flags.push(IS_ZH ? '材质模糊' : 'MAT_MISMATCH');
    if (r.non_white) flags.push(IS_ZH ? '非纯白底' : 'NON_WHITE');
    if (r.low_res) flags.push('<1000px');
    const tr = document.createElement('tr');
    tr.className = 'row-item';
    tr.dataset.id = r.id;
    tr.onclick = () => inspectRow(r);
    tr.innerHTML =
      '<td style="font-family:monospace;font-weight:900;">' + r.id + '</td>' +
      '<td><img class="thumb-mini" src="' + r.thumb + '" /></td>' +
      '<td style="font-family:monospace;font-size:12px;">' + r.asin + '<br/><span style="color:#6b7280;">' + r.dims + '</span></td>' +
      '<td><strong>' + r.title_cap + '</strong><br/><span style="color:#6b7280;font-size:12px;">' + r.vlm_type + '</span></td>' +
      '<td>' + (flags.length ? flags.map(f => '<span class="tag-fail">' + f + '</span>').join('') : '<span class="tag-ok">PASS</span>') + '</td>' +
      '<td style="max-width:300px;font-size:12px;color:#374151;">' + r.risk + '</td>';
    tb.appendChild(tr);
  }}
  if (list.length) inspectRow(list[0]);
}}

applyFilter('all');
</script>
</body>
</html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path")
    ap.add_argument("--optical", default="outputs/optical_audit.json")
    ap.add_argument("--vlm", default="outputs/vlm_blind_audit.json")
    ap.add_argument("--out-dir", default="outputs")
    args = ap.parse_args()

    csv_path = Path(args.csv_path).resolve()
    base_dir = csv_path.parent.parent
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    opt_map = {r["item_id"]: r for r in json.loads(Path(args.optical).read_text("utf-8"))}
    vlm_map = json.loads(Path(args.vlm).read_text("utf-8"))

    records = []
    model_used = ""
    with csv_path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            iid = row["item_id"]
            op = opt_map[iid]
            vl = vlm_map[iid]
            model_used = vl.get("model", model_used)
            title_mat = detect_title_material(row["title"], row["features_snippet"])
            vlm_mat = (vl.get("visible_material") or "unclear").lower()
            has_title_cap = bool((row.get("title_capacity") or "").strip())
            cap_blind_fail = has_title_cap and (not bool(vl.get("can_verify_exact_capacity")))
            no_scale_ref = not bool(vl.get("has_scale_reference"))
            overlay_or_props = bool(vl.get("has_overlay_text_or_badge")) or bool(vl.get("has_extra_props_or_lifestyle_bg"))
            mat_mismatch = (title_mat != "unspecified") and (vlm_mat != title_mat)
            non_white_bg = not bool(op["white_bg_pass"])
            low_res = not bool(op["zoom_ready"])
            any_flag = cap_blind_fail or no_scale_ref or overlay_or_props or non_white_bg or low_res

            records.append({
                **row,
                **op,
                "title_material": title_mat,
                "vlm_product_type": vl.get("product_type", ""),
                "vlm_material": vlm_mat,
                "can_verify_exact_capacity": bool(vl.get("can_verify_exact_capacity")),
                "visible_capacity_text": vl.get("visible_capacity_text", "none"),
                "has_scale_reference": bool(vl.get("has_scale_reference")),
                "has_overlay_text_or_badge": bool(vl.get("has_overlay_text_or_badge")),
                "has_extra_props_or_lifestyle_bg": bool(vl.get("has_extra_props_or_lifestyle_bg")),
                "blind_clarity_score": int(vl.get("blind_clarity_score", 3)),
                "blind_risk_note": vl.get("blind_risk_note", ""),
                "capacity_blind_fail": cap_blind_fail,
                "no_scale_ref": no_scale_ref,
                "overlay_or_props": overlay_or_props,
                "material_mismatch": mat_mismatch,
                "non_white_bg": non_white_bg,
                "low_res": low_res,
                "any_flag": any_flag,
            })

    n = len(records)
    cap_titled = sum(1 for r in records if (r.get("title_capacity") or "").strip())
    cap_blind = sum(1 for r in records if r["capacity_blind_fail"])
    mat_titled = sum(1 for r in records if r["title_material"] != "unspecified")
    mat_mis = sum(1 for r in records if r["material_mismatch"])
    no_scale = sum(1 for r in records if r["no_scale_ref"])
    ov_props = sum(1 for r in records if r["overlay_or_props"])
    non_white = sum(1 for r in records if r["non_white_bg"])
    low_res = sum(1 for r in records if r["low_res"])
    any_flag = sum(1 for r in records if r["any_flag"])
    avg_score = round(sum(r["blind_clarity_score"] for r in records) / max(1, n), 2)

    summary = {
        "total": n,
        "model": model_used,
        "capacity_titled_total": cap_titled,
        "capacity_blind_fail": cap_blind,
        "capacity_blind_pct": round(cap_blind / max(1, cap_titled) * 100, 1),
        "no_scale_ref": no_scale,
        "no_scale_pct": round(no_scale / max(1, n) * 100, 1),
        "overlay_or_props": ov_props,
        "overlay_or_props_pct": round(ov_props / max(1, n) * 100, 1),
        "material_titled_total": mat_titled,
        "material_mismatch": mat_mis,
        "material_mismatch_pct": round(mat_mis / max(1, mat_titled) * 100, 1),
        "non_white_bg": non_white,
        "non_white_bg_pct": round(non_white / max(1, n) * 100, 1),
        "low_res": low_res,
        "low_res_pct": round(low_res / max(1, n) * 100, 1),
        "any_flag": any_flag,
        "any_flag_pct": round(any_flag / max(1, n) * 100, 1),
        "avg_blind_clarity_score": avg_score,
    }

    (out_dir / "audit_receipt.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    csv_fields = [
        "item_id", "parent_asin", "rating", "rating_number", "width", "height", "white_bg_pass",
        "fg_area_ratio", "title_capacity", "can_verify_exact_capacity", "capacity_blind_fail",
        "has_scale_reference", "overlay_or_props", "title_material", "vlm_material", "material_mismatch",
        "blind_clarity_score", "blind_risk_note", "title",
    ]
    with (out_dir / "audit_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=csv_fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(records)

    for lang in ("zh", "en"):
        html_out = build_dashboard_html(records, summary, lang, base_dir)
        (out_dir / f"vision_audit_dashboard_{lang}.html").write_text(html_out, encoding="utf-8")

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
